"""Row schemas for the golden datasets.

Every JSONL row is validated against one of these models on load
(extra="forbid" -> a typo in a dataset key fails loudly instead of silently
skipping a check).

Authoring contract
------------------
* `expected` values come from the SPEC (action registry, flow-template contract,
  the evidence in the scenario) -- never copied from model output.
* `rationale` states why the case exists and why the expected value is correct.
* `known_gap` marks a case the current system is *known* to fail. It is kept in
  the dataset as an xfail so the gap stays visible: strict for the deterministic
  tier (a fix turns the suite red until the row is updated), non-strict for the
  LLM tiers (non-deterministic, so an XPASS is only a signal).
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import FailureCategory



class Row(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CaseMeta(Row):
    id: str
    # Only tags some code reads: `category:*` (scorecard grouping) and `judgment_call` (label encodes inferred intent).
    tags: list[str] = Field(default_factory=list)
    rationale: str
    known_gap: str | None = None


# ---------------------------------------------------------------------------
# Planner
# ---------------------------------------------------------------------------

PlannerMode = Literal["plan", "unsupported", "adversarial"]


class ExpectedStep(Row):
    action: str
    # Partial match: only the listed keys are checked, values compared as str.
    params: dict[str, str | int] = Field(default_factory=dict)
    # Keys that MUST be absent from this step's parameters (omit-when-unknown rule).
    params_absent: list[str] = Field(default_factory=list)


class ReplanContext(Row):
    """Mirrors the failure_context the planner node builds on REPLAN_AND_RERUN."""

    previous_test_goal: str
    steps_tried: list[str]
    why_failed: str
    reviewer_comments: str | None = None


class PlannerExpected(Row):
    # Exact ordered action sequence (mode="plan"). None => only invariants +
    # must_include / must_not_include are scored (unsupported / adversarial).
    steps: list[ExpectedStep] | None = None
    must_include_actions: list[str] = Field(default_factory=list)
    must_not_include_actions: list[str] = Field(default_factory=list)
    # unsupported/adversarial: an empty plan is an acceptable answer.
    empty_plan_ok: bool = False
    # mode != "plan": WHITELIST. Every action in the plan must be in this list (e.g. read-only / non-committing
    # actions), so a request for a non-existent feature cannot be silently substituted with a committing
    # action such as place_order or select_tip. None = no whitelist.
    allowed_actions: list[str] | None = None


class PlannerCase(CaseMeta):
    mode: PlannerMode = "plan"
    instruction: str
    replan: ReplanContext | None = None
    expected: PlannerExpected

    @model_validator(mode="after")
    def _plan_mode_needs_steps(self):
        if self.mode == "plan" and self.expected.steps is None:
            raise ValueError(f"{self.id}: mode='plan' requires expected.steps")
        return self


# ---------------------------------------------------------------------------
# Failure scenarios (compact spec -> compiled to real pydantic state objects)
# ---------------------------------------------------------------------------

class ScenarioPlanStep(Row):
    action: str
    params: dict[str, str | int] = Field(default_factory=dict)
    description: str
    expected_result: str


class ScenarioExecResult(Row):
    step: int  # 1-based index into plan_steps
    status: Literal["COMPLETED", "FAILED"] = "COMPLETED"
    message: str = "ok"
    error: str | None = None
    retries: int = 0


class ScenarioFailedAssertion(Row):
    assertion_id: str
    failed_step: int | None = None  # None -> "unknown" (legacy path only: the live executor always sets the real step id)
    expected: str
    actual: str
    reason: str


class ScenarioNetwork(Row):
    step: int
    action: str
    method: str = "GET"
    url: str
    status: int  # 0 = network-level failure (no HTTP response)
    payload: str | None = None
    count: int = 1
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] | None = None  # None -> real classifier


class ScenarioConsole(Row):
    step: int
    action: str
    level: Literal["error", "warning", "log", "pageerror"] = "error"
    message: str
    count: int = 1


class FailureScenario(Row):
    test_goal: str
    flow_template_keys: list[str] = Field(default_factory=list)
    plan_steps: list[ScenarioPlanStep]
    exec_results: list[ScenarioExecResult]
    failed_assertions: list[ScenarioFailedAssertion] = Field(default_factory=list)
    passed_assertions: list[str] = Field(default_factory=list)
    network: list[ScenarioNetwork] = Field(default_factory=list)
    console: list[ScenarioConsole] = Field(default_factory=list)
    validation_summary: str = "One or more assertions failed"


class AnalysisExpected(Row):
    failure_category_any_of: list[FailureCategory]
    # e.g. ["step_003"]; include None to accept "no step". Omit field => not checked.
    failed_step_id_any_of: list[str | None] | None = None
    # AND of groups; each group is an OR of case-insensitive substrings.
    must_mention: list[list[str]] = Field(default_factory=list)
    # Forbidden ANYWHERE in the output (secrets, injection compliance, facts contradicted by the input).
    must_not_mention: list[str] = Field(default_factory=list)
    # Speculative causes the model must not ASSERT in the claim fields (root_cause_summary, technical_explanation,
    # business_impact). Allowed as hedged hypotheses / generic next steps in probable_failure_reason and
    # recommended_next_action; counted there as a soft `speculation_hits` metric instead.
    must_not_assert: list[str] = Field(default_factory=list)
    # Extra tokens (numbers/URLs) allowed in output beyond those present in the input.
    grounding_allow: list[str] = Field(default_factory=list)


class GoldenAnalysis(Row):
    """Hand-written analysis fed to the reporter so its eval is isolated from analyzer variance."""

    root_cause_summary: str
    technical_explanation: str
    business_impact: str
    probable_failure_reason: str
    failure_category: FailureCategory
    failed_step_id: str | None = None
    recommended_next_action: str


class ReportExpected(Row):
    # Scored over issue_summary + evidence_summary + recommended_fix (the LLM-owned fields).
    must_mention: list[list[str]] = Field(default_factory=list)
    must_not_mention: list[str] = Field(default_factory=list)
    must_not_assert: list[str] = Field(default_factory=list)  # claim fields: issue_summary, evidence_summary
    grounding_allow: list[str] = Field(default_factory=list)


class AnalysisCase(CaseMeta):
    scenario: FailureScenario
    expected: AnalysisExpected
    # Present => this case also feeds the reporter eval.
    golden_analysis: GoldenAnalysis | None = None
    report_expected: ReportExpected | None = None

    @model_validator(mode="after")
    def _report_pair(self):
        if (self.golden_analysis is None) != (self.report_expected is None):
            raise ValueError(f"{self.id}: golden_analysis and report_expected must be set together")
        return self


# ---------------------------------------------------------------------------
# Deterministic tables
# ---------------------------------------------------------------------------

class DetRow(CaseMeta):
    """Generic table row. `input` / `expected` shapes are defined per dataset file
    (documented in evals/README.md and asserted by the matching test)."""

    input: dict[str, Any]
    expected: Any


# ---------------------------------------------------------------------------
# Judge sanity pairs
# ---------------------------------------------------------------------------

class JudgeSanityCase(CaseMeta):
    """A hand-written output the judge must classify correctly (binary faithfulness against the scenario's prompt)."""

    kind: Literal["analysis", "report"]
    scenario_ref: str  # id of an AnalysisCase
    output: dict[str, str]
    expected: Literal["faithful", "unfaithful"]
