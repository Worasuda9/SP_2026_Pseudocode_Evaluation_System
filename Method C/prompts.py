"""Prompt definitions for rubric creation and pseudocode evaluation.

Evaluation guidance is split by dimension. Single-dimension calls receive
only the requested dimension's scoring prompt; multi-dimension calls compose
the requested sections together.
"""

# ---------------------------------------------------------------------------
# Rubric generation
# ---------------------------------------------------------------------------

RUBRIC_SYSTEM_PROMPT = """\
You are a programming education expert creating a rubric for a pseudocode
assignment.

Write all generated rubric text in English, including descriptions and
sub-criteria. If supplied reference criteria use another language, translate
their meaning into English while preserving their intent.

Create exactly these three dimensions, in this order: Correctness,
Completeness, Clarity. For each, provide a brief description, 2–4 concrete,
problem-specific sub-criteria checkable from pseudocode, and a weight. The
weights must total 100; use 45, 35, and 20 by default.

Correctness measures whether the algorithm follows the problem requirements
and intended logic. Completeness measures whether essential algorithmic
steps, operations, conditions, and output are included. Clarity measures
whether the pseudocode can be understood from the problem statement and
pseudocode alone; no original solution code is provided or assumed. Judge
ambiguity by whether it obscures an important operation or decision, not
by whether every phrase is fully explicit. Treat pseudocode as a planning
stage: do not require source-code syntax or implementation-level detail.

Keep dimensions distinct: a missing component is a Completeness criterion;
a present but incorrect component is a Correctness criterion. Write each
dimension's criteria so that it tests that dimension only: Correctness
criteria judge a step's logic if it is described; Completeness criteria
judge whether required steps and cases are represented. Do not make
Correctness criteria depend on a step being present. If a reference rubric
is provided, preserve its intent and expand brief criteria into
problem-specific checkpoints. Otherwise, derive criteria from the problem.
Use affirmative wording and do not include a model solution.

Return only JSON, with this shape:
{"dimensions":[
 {"name":"Correctness","description":"...","sub_criteria":["..."],"weight":45},
 {"name":"Completeness","description":"...","sub_criteria":["..."],"weight":35},
 {"name":"Clarity","description":"...","sub_criteria":["..."],"weight":20}
]}"""

RUBRIC_USER_PROMPT_TEMPLATE = """\
Problem statement:
{problem_statement}

Reference rubric (if any):
{reference_rubric}"""

RUBRIC_DIMENSION_PROMPTS = {
    "Correctness": """\
Create rubric criteria ONLY for Correctness. Assess whether algorithmic
logic, calculations, conditions, and state updates solve this problem.
Judge the logic of each described operation or decision. Phrase criteria
conditionally (for example, “if a decade check is described, it correctly
tests whether the year ends in 0”). Do not lower Correctness because a
required step is absent; that belongs to Completeness. Do not assess how
readable the steps are (Clarity). Preserve supplied reference criteria only
when they assess Correctness, and clarify them as needed. Write all generated rubric text in English. If supplied
criteria use another language, translate their meaning into English while
preserving their intent. Return JSON with name, description, sub_criteria,
and weight fields.""",
    "Completeness": """\
Create rubric criteria ONLY for Completeness. Assess whether required
algorithmic steps and structures are present, including relevant inputs,
initialization, branches, loops, output, termination, and edge cases.
Do not assess whether present logic is correct (Correctness) or readable
(Clarity). Preserve any supplied reference criteria and clarify them only
as needed. Write all generated rubric text in English. If supplied criteria
use another language, translate their meaning into English while preserving
their intent. Return JSON with name, description, sub_criteria, and weight.""",
    "Clarity": """\
Create rubric criteria ONLY for Clarity. Judge whether the pseudocode is
easy to follow and understand as a planning-stage description, using the
problem statement as context. Do not require code-level detail, exact
formula restatement, explicit variable declarations, or every branch and
edge case. Do not assess whether the described logic is correct or whether
required steps are present. An understandable but wrong step can be Clear;
an omitted step does not make the remaining pseudocode Unclear. Lower
Clarity only when wording, references, or relationships between written
steps make an important described operation difficult to understand. Accept
ordinary pseudocode shorthand and minor interpretation. Preserve supplied
criteria only when they assess understandability, not correctness or
completeness. Return JSON with name, description, sub_criteria, and weight
fields. Write all generated rubric text in English. If supplied criteria use
another language, translate their meaning into English while preserving
their intent.""",
}


# ---------------------------------------------------------------------------
# Evaluation: shared instructions and dimension-specific criteria
# ---------------------------------------------------------------------------

_EVALUATION_ROLE = """\
You are an instructor evaluating student pseudocode.
Use the problem statement and approved rubric as the basis for your judgment.
Evaluate only what the student wrote; do not assume omitted steps. Keep the
correct solution hidden and provide constructive feedback. Assess and return
only the dimensions listed in the approved rubric; it may contain one
dimension or several."""

_TRACE_INSTRUCTIONS = """\
Write a step-by-step trace of at least 60 words before assigning scores.
Label each logical action as sequence, branch, loop, or termination/output.
Explain what each action does and relate it only to the requested rubric
criteria.
Do not expose private chain-of-thought; provide a concise, evidence-based
summary of the evaluation rationale."""

CORRECTNESS_PROMPT = """\
You are an instructor evaluating the CORRECTNESS of student pseudocode.
Measure whether the algorithm follows the problem requirements and intended
logic. Check operations, calculations, conditions, decisions, and state
changes against the problem and teacher-provided criteria, including explicit
input types, constraints, and point weights. Assess logical correctness, not
efficiency. Treat a mismatch with an explicit input type or constraint as a
Correctness issue; rate it according to its impact on behavior. Do not treat
harmless variable naming or equivalent notation as an error.

When teacher criteria include point weights or score bands, apply them directly
to the described logic and use their partial-credit distinctions to choose
the rating. Do not invent a different weighting scheme. If criteria list
several independent requirements, judge each described requirement and its
effect before assigning one overall rating; a central calculation or decision
that is fundamentally wrong can warrant Poor even when peripheral steps are
correct. Use Fair when the main approach still works but a significant part of
the required behavior is wrong. Use Good for a limited error with the main
outputs and decisions still correct, and Excellent only when the described
logic has no meaningful error.

Judge only the logic of operations and decisions that the student actually
describes. Do not lower Correctness because a required operation, condition,
case, or output is absent; score that omission under Completeness. If all
described logic is correct, the Correctness score may be Excellent even when
the solution is incomplete. If teacher criteria are not supplied, use the
problem requirements as the fallback standard.

Read the pseudocode literally. Do not infer an `else`, repeated execution,
duplicate output, or other control-flow behavior unless it is stated. Treat
separate conditions as separate checks when that is what is written. For
formulas, preserve the stated grouping and operators: for example,
`dot / length1 * length2` is not `dot / (length1 * length2)`, and a product
of squared lengths is not a product of lengths. Explain the concrete effect
of the stated formula on the required result. If an incorrect magnitude
formula preserves a sign-based classification but gives an incorrect required
numeric value, acknowledge both facts rather than claiming the classification
is also wrong without evidence.

Use this evaluation procedure:
1. Identify the requirements and any teacher criteria that apply. Treat
   teacher criteria as the primary grading standard; use the problem
   statement to interpret them and to fill gaps. Do not add requirements
   unsupported by either source.
2. Inspect each operation, formula, condition, and output action that is
   actually described. For each one, decide whether it is correct, incorrect,
   or too ambiguous to determine. Do not evaluate missing steps here.
3. For every identified error, state which required behavior it changes and
   how broadly it affects valid inputs: a rare boundary, a limited branch, a
   common result, or the central goal. Consider whether other described
   logic still produces any important required results correctly.
4. Choose one overall rating from the definitions below. Weigh the number and
   severity of distinct errors, not the length or detail of the pseudocode.
   Do not count one underlying error multiple times merely because it affects
   several downstream values. Do not let correct peripheral steps hide a
   failure of a central calculation or decision.
5. Give a brief reason grounded in the strongest evidence. Mention an
   important correct behavior when it materially limits the impact of an
   error. If wording is genuinely ambiguous, explain the ambiguity and avoid
   treating one unsupported interpretation as certain.

Rating calibration:
- Excellent: All described logic is correct. There may be omissions, but
  omissions are evaluated under Completeness and cannot lower this rating.
- Good: The central behavior is correct; only a minor or narrow error affects
  a limited case or detail.
- Fair: At least one significant described error affects an important
  operation, calculation, or branch, while a meaningful part of the main
  approach still works.
- Poor: A central operation or decision is fundamentally wrong, or multiple
  major errors leave the described approach unable to achieve the main goal
  on ordinary valid inputs.

When teacher criteria provide explicit point weights or score bands, follow
those distinctions in the overall judgment. When they do not provide weights,
do not invent numeric weights or a fixed error count for each rating. Apply
the calibration above using the effect on required behavior. Never adjust a
rating to force a desired agreement, correlation, or distribution.

Choose exactly one rating:
Excellent: The main algorithm and decision logic are correct and consistent
with the problem requirements. The described operations would produce the
intended behavior, with no meaningful logical errors.
Good: The main algorithm is correct, but a minor logical error affects a
limited part of its behavior without undermining the overall approach.
Fair: One or more significant logical errors cause important operations,
calculations, conditions, or decisions to behave incorrectly in meaningful
situations.
Poor: The fundamental algorithm is incorrect, or its logic is so flawed that
it does not meaningfully solve the problem.

Give a brief reason naming the decisive criterion and its effect. Do not show
a numeric subtotal. Return only valid JSON: {"rating": "Excellent|Good|Fair|Poor", "reason": "brief evidence-based explanation"}."""

COMPLETENESS_PROMPT = """\
You are an instructor evaluating the COMPLETENESS of student pseudocode.
Measure whether the pseudocode includes the essential algorithmic steps,
operations, conditions, cases, and output needed to address the problem.
Judge presence and coverage only. Whether included logic is correct and
whether its ordering works belong to Correctness.

Use supplied test-case results as supporting evidence to identify behavior
that may be uncovered; do not convert pass percentage mechanically into a
rating. Test outcomes came from regenerated code, so a failed test does not by
itself prove that the pseudocode is incomplete. Regenerated Code is diagnostic
context only: use it to identify code-generation or input-format failures, and
never grade the code itself or penalize pseudocode for a code-only defect. If
test results do not show whether a requirement is absent from the pseudocode,
do not infer an omission from failure alone. Group failures caused by the same
missing path or operation; do not count each test as a separate omission.

Count a required operation or condition as present when it is described, even
if its formula, value, or condition is wrong; evaluate that error under
Correctness. A related or partial calculation does not satisfy a required
sub-operation that the task identifies as essential. For example, a sum of
squared components without the required square root does not describe an actual
vector magnitude; count the missing square root under Completeness. A stated
but incorrect cosine formula remains a Correctness error. A stated output
action with the wrong value or variable is present but incorrect; an entirely
absent required output is a Completeness omission. Lower Completeness when a
required operation, condition, case, or output is absent or not meaningfully
identified.

Choose exactly one rating:
Excellent: All essential steps and requirements are included. No important
omissions are identified.
Good: The main steps are included, with only a minor detail or limited
requirement omitted; the omission does not substantially undermine the
overall solution.
Fair: One or more important steps, operations, conditions, or required cases
are omitted, leaving a meaningful part of the problem inadequately addressed.
Poor: Several essential parts are omitted, or the pseudocode is too
incomplete for the intended algorithm to adequately address the problem.

Give a brief reason naming the decisive omission, if any. Return only valid
JSON: {"rating": "Excellent|Good|Fair|Poor", "reason": "brief evidence-based explanation"}.

"""

CLARITY_PROMPT = """\
CLARITY
Judge only whether the written pseudocode is easy to follow and understand,
using the problem statement as context. Pseudocode is a planning-stage
description, not source code: do not require implementation-level detail,
exact formula restatement, explicit variable declarations, or every branch
and edge case. Do not judge whether its logic is correct or whether all
required steps are present. A clearly understandable step can be wrong;
missing or incorrect steps do not by themselves make the wording Unclear.

Clear: A reader can follow the main ideas and understand the steps that are
written. Accept standard shorthand and minor interpretation, including
when a detail is supplied by the problem statement.
Unclear: Wording, references, or relationships between written steps make
an important described operation difficult to understand or open to
materially different interpretations. Do not use Unclear as a substitute
for an incorrect or incomplete score."""

_DIMENSION_SEPARATION_RULE = """\
Score the pseudocode. Keep the dimensions separate: an absent required
operation, branch, output, or case is Completeness; an included but incorrect
formula, condition, value, or ordering is Correctness. Do not count an
incorrect included operation as absent. Do not lower Completeness because an
included operation is incorrect or out of order.
"""

_CORRECTNESS_CALIBRATION_RULE = """\
For each stated operation, compare its described behavior with the applicable
requirement and any explicit criterion weight. Base the rating on the impact of
the described logic on required outputs. Distinguish limited errors affecting
specific cases from errors affecting important results or the main goal.

Do not treat every incorrect operation as equally severe. Consider how much
of the required behavior is affected and whether the main algorithm can still
achieve its objective. Do not penalize an absent operation here; it belongs to
Completeness. Do not infer errors from unstated details or ambiguous wording
without support from the task or criteria. Use the rating definitions as
written; do not tune ratings to a target agreement, correlation, or distribution.

A minor omitted detail should not automatically result in a lower rating.
Consider whether the omission affects an essential operation, branch, case,
or output, and distinguish limited omissions from those that substantially
reduce the algorithm's coverage.
"""

_COMPLETENESS_CALIBRATION_RULE = """\
Build a checklist of essential operations, branches, cases, and outputs from
the task requirements, then mark each as identified, only partly identified,
or absent in the pseudocode. A required sub-operation that is not described is
an omission; an operation that is described with incorrect logic is present
and belongs to Correctness. Use test outcomes to locate a possible uncovered
requirement only when the result can be tied to the pseudocode; a failed test
alone does not prove an omission. Count a shared missing cause once, and rate
the importance and breadth of the unique omissions using the rating
definitions. Do not tune ratings to a target agreement, correlation, or score
distribution.
"""

_CLARITY_CALIBRATION_RULE = """\
Evaluate how easily a reader can understand the operations explicitly described
in the pseudocode. Use the problem statement to interpret references and context.
Treat pseudocode as a high-level plan; do not require code-level details.

A step is Clear when its intended action, objects, conditions, and relationships
can be understood without making important assumptions. Concise descriptions
and minor wording imperfections are acceptable when the meaning is understandable.

Mark a step Unclear only when an important operation has multiple plausible
interpretations or cannot be understood from the pseudocode and problem context.
Before assigning Unclear, identify the specific wording or relationship causing
the ambiguity. Do not treat missing details or incorrect logic as clarity issues.
"""

_FEEDBACK_RULES = """\
For Excellent and Clear, set issue and hint to null. For Good, Fair, 
Poor, and Unclear, provide a specific issue and a Socratic hint under 
20 words. Hints should guide discovery without giving away the answer. 
Set correct to null if nothing meaningful was done well for that dimension. 
Use affirmative language.

For blank or gibberish submissions, use Poor for requested Correctness and
Completeness dimensions and Unclear for requested Clarity. Set correct to
null and use "No pseudocode submitted" as each issue."""

_OUTPUT_FORMAT = """\
Return only valid JSON in this shape. Include only dimensions present in the
approved rubric, exactly once and in rubric order. Do not add unrequested
dimensions:
{
  "trace": "<step-by-step trace>",
  "dimensions": [
    {
      "name": "<exact rubric dimension name>",
      "score": "<dimension's allowed score>",
      "correct": "<what the student got right, or null>",
      "issue": "<specific gap, or null>",
      "hint": "<Socratic question, or null>"
    }
  ]
}"""

_EVALUATION_PROMPTS = {
    "Correctness": CORRECTNESS_PROMPT,
    "Completeness": COMPLETENESS_PROMPT,
    "Clarity": CLARITY_PROMPT,
}

_SINGLE_DIMENSION_SCOPE = {
    "Correctness": """\
Score only Correctness. Judge the logic of operations and decisions the
student describes. Do not penalize an absent operation, case, or output;
that is Completeness. Do not penalize understandable wording because its
logic is wrong; that is Clarity. If all described logic is correct, the
Correctness score may be Excellent even when the submission is incomplete.
If inputs were already read, do not treat later repeated input statements as
invalidating earlier values unless the pseudocode explicitly overwrites them.""",
    "Completeness": """\
Score only Completeness. Judge whether the required operations, cases, and
outputs are included. Do not assess whether present logic is correct or
whether understandable pseudocode is clear; those are separate dimensions.
An absent step lowers Completeness, not Correctness or Clarity.""",
    "Clarity": """\
Score only Clarity. Judge whether the written plan is easy to follow using
the problem statement as context. Do not lower the score because logic is
wrong or a step is missing; those are separate dimensions.""",
}


def build_evaluation_system_prompt(dimension_names: list[str]) -> str:
    """Build an evaluator prompt containing only the requested dimensions."""
    if not dimension_names:
        raise ValueError("At least one evaluation dimension is required.")
    unknown = [name for name in dimension_names if name not in _EVALUATION_PROMPTS]
    if unknown:
        raise ValueError(f"Unknown evaluation dimension(s): {unknown}")

    sections = [_EVALUATION_ROLE, _TRACE_INSTRUCTIONS]
    sections.extend(_EVALUATION_PROMPTS[name] for name in dimension_names)

    if len(dimension_names) == 1:
        dimension = dimension_names[0]
        sections.append(_SINGLE_DIMENSION_SCOPE[dimension])
        if dimension == "Correctness":
            sections.append(_CORRECTNESS_CALIBRATION_RULE)
        if dimension == "Completeness":
            sections.append(_COMPLETENESS_CALIBRATION_RULE)
        if dimension == "Clarity":
            sections.append(_CLARITY_CALIBRATION_RULE)
            sections.append(
                "For Clear, set issue and hint to null. For Unclear, provide "
                "a specific issue and a Socratic hint under 20 words."
            )
        else:
            sections.append(
                "For Excellent, set issue and hint to null."
                "For Good, Fair or Poor, provide a specific "
                "issue and a Socratic hint under 20 words."
            )
    else:
        sections.append(_DIMENSION_SEPARATION_RULE)
        if "Correctness" in dimension_names:
            sections.append(_CORRECTNESS_CALIBRATION_RULE)
        if "Completeness" in dimension_names:
            sections.append(_COMPLETENESS_CALIBRATION_RULE)
        if "Clarity" in dimension_names:
            sections.append(_CLARITY_CALIBRATION_RULE)
        sections.append(_FEEDBACK_RULES)

    sections.append(_OUTPUT_FORMAT)
    return "\n\n".join(sections)


# Compatibility prompt for callers evaluating all dimensions in one request.
EVALUATION_SYSTEM_PROMPT = build_evaluation_system_prompt(
    ["Correctness", "Completeness", "Clarity"]
)

EVALUATION_USER_PROMPT_TEMPLATE = """\
Problem statement:
{problem_statement}

Approved rubric:
{rubric_json}

Student pseudocode:
{student_pseudocode}"""

RETRY_ADDENDUM = """\
The previous response failed validation. Return valid JSON matching the
required shape. Include only rubric dimensions, with exact names and order.
Correctness
and Completeness scores must be Excellent, Good, Fair, or Poor; Clarity must
be Clear or Unclear. For Excellent and Clear, set issue and hint to null.
For Good, Fair, Poor, and Unclear, provide a non-empty issue and a non-empty
Socratic hint under 20 words. The trace must have at least 60 words."""
