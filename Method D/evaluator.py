"""Isolated evaluator for pseudocode with its generated Python translation."""

from __future__ import annotations

import json
import re

from prompts2 import DIMENSIONS, build_code_assisted_system_prompt, build_code_assisted_user_prompt


_SCORES = {
    "Correctness": {"Excellent", "Good", "Fair", "Poor"},
    "Completeness": {"Excellent", "Good", "Fair", "Poor"},
    "Clarity": {"Clear", "Unclear"},
}


def _parse_response(raw: str) -> dict:
    text = raw.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end < start:
            raise ValueError("The model did not return a JSON object.")
        parsed = json.loads(text[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("The model response must be a JSON object.")
    return parsed


def _validate(response: dict, dimension: str) -> dict:
    trace = response.get("trace")
    if not isinstance(trace, str) or len(trace.split()) < 60:
        raise ValueError("The trace must contain at least 60 words.")
    rows = response.get("dimensions")
    if not isinstance(rows, list):
        raise ValueError("Expected a dimensions list.")
    matches = [row for row in rows if isinstance(row, dict) and row.get("name") == dimension]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {dimension} dimension result.")
    row = matches[0]
    # Match the direct evaluator's compatibility with older four-level clarity
    # responses while retaining the current two-level clarity scale.
    if dimension == "Clarity":
        row["score"] = {
            "Excellent": "Clear",
            "Good": "Clear",
            "Fair": "Unclear",
            "Poor": "Unclear",
        }.get(str(row.get("score", "")).strip().title(), row.get("score"))
    if row.get("score") not in _SCORES[dimension]:
        raise ValueError(f"Invalid {dimension} score: {row.get('score')!r}.")
    for key in ("correct", "issue", "hint"):
        if row.get(key) is not None and not isinstance(row.get(key), str):
            raise ValueError(f"{key} must be a string or null.")
    # Match the direct evaluator's normalization instead of spending a retry
    # on fixable issue/hint null inconsistencies.
    if row["score"] in {"Excellent", "Clear"}:
        row["issue"] = None
        row["hint"] = None
    elif row["score"] in {"Good", "Fair", "Poor", "Unclear"}:
        if not row.get("issue"):
            qualifier = "noticeable" if row["score"] == "Good" else "significant"
            row["issue"] = f"A {qualifier} gap remains in {dimension.lower()}."
        if not row.get("hint"):
            row["hint"] = f"Can you think of a way to improve the {dimension.lower()}?"
    return {"dimensions": [row], "trace": trace}


async def _evaluate_dimension(
    problem_statement: str,
    dimension: str,
    pseudocode: str,
    generated_code: str | dict[str, str],
    criteria: str,
    call_evaluation,
    test_case_results: str = "",
) -> dict:
    system_prompt = build_code_assisted_system_prompt(dimension)
    retry_note = ""
    last_error = None
    retry_attempted = False
    for attempt in range(2):
        user_prompt = build_code_assisted_user_prompt(
            problem_statement=problem_statement,
            dimension=dimension,
            pseudocode=pseudocode,
            generated_code=generated_code,
            criteria=criteria,
            test_case_results=test_case_results,
            retry_note=retry_note,
        )
        try:
            response = call_evaluation(system_prompt, user_prompt)
            if hasattr(response, "__await__"):
                response = await response
            raw = response[-1] if isinstance(response, tuple) else response
            result = _validate(_parse_response(raw), dimension)
            result["retry_attempted"] = retry_attempted
            return result
        except Exception as exc:
            last_error = exc
            retry_attempted = True
            retry_note = f"Your previous response was invalid: {exc}. Return corrected JSON matching the schema."
    raise ValueError(f"{dimension} evaluation failed after one retry: {last_error}")


async def evaluate_submission(
    problem_statement: str,
    pseudocode: str,
    generated_code: str | dict[str, str],
    criteria: dict[str, str] | None = None,
    call_evaluation=None,
    test_case_results: str = "",
) -> dict:
    """Evaluate each dimension separately through the supplied model callback."""
    if call_evaluation is None:
        raise ValueError("An evaluation model callback is required.")
    criteria = criteria or {}
    dimensions = []
    dimension_results = {}
    traces = {}
    retry_attempted = False
    for name in DIMENSIONS:
        result = await _evaluate_dimension(
            problem_statement=problem_statement,
            dimension=name,
            pseudocode=pseudocode,
            generated_code=generated_code,
            criteria=criteria.get(name, ""),
            call_evaluation=call_evaluation,
            test_case_results=test_case_results,
        )
        dimensions.extend(result["dimensions"])
        dimension_results[name] = result["dimensions"][0]
        # Preserve each dimension's trace on its own and keep the combined
        # string for existing UI/CSV consumers.
        traces[name] = result["trace"]
        retry_attempted = retry_attempted or result.get("retry_attempted", False)
    combined_trace = "\n\n".join(
        f"{name}:\n{trace}" for name, trace in traces.items() if trace
    )
    return {
        **dimension_results,
        "dimensions": dimensions,
        "trace_by_dimension": traces,
        "trace": combined_trace,
        "retry_attempted": retry_attempted,
    }
