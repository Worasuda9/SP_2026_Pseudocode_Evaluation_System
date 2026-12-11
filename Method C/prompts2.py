"""Evaluation prompts with rubric-anchored code and test evidence."""

from __future__ import annotations

import json

from prompts import (
    EVALUATION_USER_PROMPT_TEMPLATE,
    RETRY_ADDENDUM,
    build_evaluation_system_prompt,
)

DIMENSIONS = ("Correctness", "Completeness", "Clarity")

_CODE_EVIDENCE_RULE = """\
Code-assisted evidence rule:
The generated Python versions are translations of the student's
pseudocode, not official solutions or independent references.
The problem statement, approved rubric, and student pseudocode
are the primary evidence. Assess the pseudocode first.

For Correctness, use generated code only to cross-check how
explicitly described operations were translated. A Python error
is not a pseudocode error unless the faulty logic is present in
the student's pseudocode.

For Completeness, check required operations, conditions, cases,
and outputs directly in the pseudocode. Generated code may flag
an item for review but cannot prove that it is missing.

Inspect GPT, Gemini, and Claude translations separately.
Differences may indicate translation variation; agreement does
not prove correctness. Do not use majority voting or assume a
translation is faithful because it runs or passes tests.
"""

_CORRECTNESS_RULE = """\
Correctness procedure for code-assisted evaluation:
1. Treat the problem statement, approved Correctness criteria, and student
   pseudocode as the scoring evidence. Identify the operations and decisions
   the pseudocode explicitly describes, then check their logic against the
   requirements and criteria.
2. Use all three Python versions only as cross-checks for how an explicitly
   described operation was translated. For each relevant mismatch, determine
   whether the pseudocode itself states the faulty logic or a translation
   introduced the difference. A translation-only bug is not a student
   pseudocode error. Agreement between translations does not prove correctness.
3. Support each reported correctness issue with the specific pseudocode
   operation or condition and its effect on required behavior. Do not cite a
   Python line as the sole evidence for an error. Do not infer an unstated
   operation or implementation detail from the Python.
4. Assign the score from the impact of errors in the pseudocode's described
   logic: Excellent means no meaningful logic error; Good means a limited
   error that does not undermine the approach; Fair means a significant
   error in important behavior; Poor means the fundamental approach fails.
   Missing operations, conditions, cases, or output affect Completeness, not
   Correctness. Do not lower Correctness for them.
Keep the trace concise and evidence-based; report conclusions, not private
step-by-step reasoning."""

_COMPLETENESS_RULE = """\
Completeness procedure:
1. Identify the required operations, conditions, cases, and
   outputs using the approved Completeness criteria. Use the
   problem statement for context, but do not turn every detail
   into a new scoring criterion.
2. Check each requirement directly against the pseudocode.
   Treat it as present if explicitly described or clearly
   handled by a reasonable equivalent step. Treat it as
   missing only when it is required by the criteria and is
   genuinely absent or unfinished.
3. Do not require unstated implementation details, specific
   programming-language constructs, or extra edge cases.
   An operation that is described but incorrect is present;
   evaluate its logic under Correctness.
4. Generated code evidence may flag an item for review, 
   but confirm every omission in the pseudocode against 
   an approved criterion. Do not count the same
   underlying omission more than once.
5. Assign the overall rating using the existing Completeness
   descriptions and the significance of confirmed omissions.
   Do not invent requirements or scoring thresholds.
"""

_CLARITY_RULE = """\
Clarity evidence rule:
Evaluate only the student's pseudocode: whether its wording,
organization, structure, and described steps can be understood.
Apply the existing Clarity criteria and rating descriptions.

Do not use generated Python, test outcomes, runtime behavior,
or translation quality as evidence. Do not mark pseudocode
unclear merely because it is incorrect or incomplete; focus
on whether the written logic can be understood.
"""

_TEST_EVIDENCE_RULE = """\
Test-run evidence rule:
Test outcomes come from generated Python translations, not
from executing the student's pseudocode. They do not directly
establish how the pseudocode would behave.

Use test outcomes as scoring evidence only when an approved
criterion explicitly requires test-case behavior, execution,
or results. Otherwise, do not let pass/fail status, output
differences, or runtime errors affect the rating.

When test evidence is permitted, inspect each generated
version separately and trace relevant failures back to the
pseudocode. Attribute a failure to the student only when the
faulty logic is actually described in the pseudocode.
If its source is uncertain, treat the evidence as inconclusive.

A failed test may indicate something to check for
Completeness, but it does not prove an omission. Passing
tests do not establish correctness or completeness on
untested cases. Never change a rating solely because a
generated version passes or fails.
"""

def build_code_assisted_system_prompt(dimension: str) -> str:
    """Build the assisted system prompt for one approved evaluation dimension."""
    if dimension not in DIMENSIONS:
        raise ValueError(
            f"Unsupported dimension: {dimension!r}. "
            f"Expected one of {DIMENSIONS}."
        )

    prompt = (
        f"{build_evaluation_system_prompt([dimension])}"
        f"\n\n{_CODE_EVIDENCE_RULE}"
        f"\n\n{_TEST_EVIDENCE_RULE}"
    )

    if dimension == "Correctness":
        prompt += f"\n\n{_CORRECTNESS_RULE}"
    if dimension == "Completeness":
        prompt += f"\n\n{_COMPLETENESS_RULE}"
    if dimension == "Clarity":
        prompt += f"\n\n{_CLARITY_RULE}"

    return prompt


def build_code_assisted_user_prompt(
    problem_statement: str,
    dimension: str,
    pseudocode: str,
    generated_code: str | dict[str, str],
    criteria: str = "",
    test_case_results: str = "",
    retry_note: str = "",
) -> str:
    """Build the user prompt with rubric, pseudocode, and applicable evidence."""
    if dimension not in DIMENSIONS:
        raise ValueError(
            f"Unsupported dimension: {dimension!r}. "
            f"Expected one of {DIMENSIONS}."
        )

    rubric = {
        "dimensions": [
            {
                "name": dimension,
                "sub_criteria": (
                    criteria.splitlines()
                    if criteria.strip()
                    else [
                        f"Apply the current {dimension} definition "
                        "and the problem requirements."
                    ]
                ),
            }
        ]
    }

    prompt = EVALUATION_USER_PROMPT_TEMPLATE.format(
        problem_statement=problem_statement,
        rubric_json=json.dumps(rubric, ensure_ascii=False, indent=2),
        student_pseudocode=pseudocode,
    )

    # Clarity is evaluated from pseudocode only. Excluding code translations
    # prevents translation quality from becoming an unintended signal.
    if dimension in {"Correctness", "Completeness"}:
        if isinstance(generated_code, dict):
            code_sections = "\n\n".join(
                (
                    f"{provider} generated Python translation "
                    f"(secondary evidence only):\n```python\n{code}\n```"
                )
                for provider, code in generated_code.items()
            )
        else:
            code_sections = (
                "Generated Python translation (secondary evidence only):\n"
                f"```python\n{generated_code}\n```"
            )

        prompt += (
            f"\n\n{code_sections}\n\n"
            "Use these translations only under the code-assisted evidence "
            "rules in the system instructions. Grade the student's "
            "pseudocode, not the translations."
        )

        if test_case_results.strip():
            prompt += (
                "\n\nSaved test runs by generated-code version "
                "(input, expected output, actual output, and execution status):"
                "\n\n"
                f"{test_case_results}\n\n"
                "Use these results only under the test-run evidence rule in "
                "the system instructions. They are supplementary evidence, "
                "not independent scoring criteria."
            )
    else:
        prompt += (
            "\n\nEvaluate Clarity using only the student's pseudocode. "
            "Generated Python translations and test results are intentionally "
            "not included as evidence for this dimension."
        )

    if retry_note:
        prompt += f"\n\n{RETRY_ADDENDUM}\n{retry_note}"

    return prompt