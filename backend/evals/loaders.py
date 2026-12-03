"""JSONL loading + compilation of compact failure scenarios into the real
pydantic state objects the production nodes consume.

Compilation mirrors the production pipeline on purpose:
  * text fields go through `sanitize()` (as `normalize_execution_evidence` does)
  * severity comes from the real `classify_network` / `classify_console`
so the LLM sees exactly the shape of evidence it sees in a real run.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from app.execution.evidence_classifier import classify_console, classify_network
from app.execution.security_sanitizer import sanitize
from app.models.enums import ExecutionStatus, SeverityLevel
from app.models.schemas import (
    ActionParameter, ConsoleLogArtifact, ExecutedActionResult, ExecutionEvidenceBundle,
    NetworkLogArtifact, PlannedActionStep, TestExecutionPlan, TestValidationResult,
    ValidationFailure,
)
from evals.schemas import AnalysisCase, FailureScenario, JudgeSanityCase, PlannerCase

DATASETS = Path(__file__).parent / "datasets"
_FIXED_TS = datetime(2026, 1, 1, 12, 0, 0)

T = TypeVar("T", bound=BaseModel)


def load_jsonl(path: Path, model: type[T]) -> list[T]:
    """Load + validate a JSONL file. Fails loudly on bad JSON, schema errors, duplicate ids."""
    rows: list[T] = []
    seen: set[str] = set()
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            line = line.strip()
            if not line or line.startswith("//"):
                continue
            try:
                row = model.model_validate(json.loads(line))
            except Exception as exc:  # re-raise with file:line so authors can find it
                raise ValueError(f"{path.name}:{lineno}: {exc}") from exc
            row_id = getattr(row, "id")
            if row_id in seen:
                raise ValueError(f"{path.name}:{lineno}: duplicate id {row_id!r}")
            seen.add(row_id)
            rows.append(row)
    return rows


def load_planner_cases() -> list[PlannerCase]:
    return load_jsonl(DATASETS / "planner.jsonl", PlannerCase)


def load_analysis_cases() -> list[AnalysisCase]:
    return load_jsonl(DATASETS / "failure_analysis.jsonl", AnalysisCase)


def load_judge_sanity_cases() -> list[JudgeSanityCase]:
    return load_jsonl(DATASETS / "judge_sanity.jsonl", JudgeSanityCase)


def load_det(name: str):
    from evals.schemas import DetRow
    return load_jsonl(DATASETS / "deterministic" / f"{name}.jsonl", DetRow)


# ---------------------------------------------------------------------------
# Scenario compilation
# ---------------------------------------------------------------------------

def _sid(step: int) -> str:
    return f"step_{step:03d}"


def compile_scenario(s: FailureScenario) -> dict:
    """FailureScenario -> {plan, validation_result, executed_action_results, evidence_bundle}."""
    n_steps = len(s.plan_steps)
    for ref in [r.step for r in s.exec_results] + [n.step for n in s.network] + [c.step for c in s.console]:
        if not 1 <= ref <= n_steps:
            raise ValueError(f"scenario references step {ref} but plan has {n_steps} steps")

    plan = TestExecutionPlan(
        plan_id="plan_eval",
        test_goal=s.test_goal,
        planned_steps=[
            PlannedActionStep(
                step_id=_sid(i),
                sequence_number=i,
                action_name=p.action,
                action_description=p.description,
                parameters=[ActionParameter(key=k, value=v) for k, v in p.params.items()],
                expected_result=p.expected_result,
            )
            for i, p in enumerate(s.plan_steps, start=1)
        ],
        flow_template_keys=s.flow_template_keys,
        created_at=_FIXED_TS,
    )

    executed = [
        ExecutedActionResult(
            step_id=_sid(r.step),
            action_name=s.plan_steps[r.step - 1].action,
            execution_status=ExecutionStatus(r.status),
            execution_message=r.message,
            started_at=_FIXED_TS,
            completed_at=_FIXED_TS,
            retry_attempts=r.retries,
            error_message=sanitize(r.error),
        )
        for r in s.exec_results
    ]

    validation = TestValidationResult(
        validation_status=ExecutionStatus.FAILED if (s.failed_assertions or any(r.status == "FAILED" for r in s.exec_results)) else ExecutionStatus.PASSED,
        passed_assertions=s.passed_assertions,
        failed_assertions=[
            ValidationFailure(
                assertion_id=f.assertion_id,
                failed_step_id=_sid(f.failed_step) if f.failed_step else "unknown",
                expected_value=f.expected,
                actual_value=f.actual,
                failure_reason=sanitize(f.reason),
            )
            for f in s.failed_assertions
        ],
        validation_summary=s.validation_summary,
        validated_at=_FIXED_TS,
    )

    network = [
        NetworkLogArtifact(
            request_id=f"req_{i}",
            step_id=_sid(n.step),
            request_url=sanitize(n.url),
            http_method=n.method,
            status_code=n.status,
            response_payload=sanitize(n.payload),
            timestamp=_FIXED_TS,
            action_name=n.action,
            severity=SeverityLevel(n.severity) if n.severity else classify_network(n.status, n.url),
            occurrence_count=n.count,
        )
        for i, n in enumerate(s.network)
    ]
    console = [
        ConsoleLogArtifact(
            log_id=f"console_{i}",
            step_id=_sid(c.step),
            log_level=c.level,
            message=sanitize(c.message),
            timestamp=_FIXED_TS,
            action_name=c.action,
            severity=classify_console(c.level),
            occurrence_count=c.count,
        )
        for i, c in enumerate(s.console)
    ]
    bundle = ExecutionEvidenceBundle(screenshots=[], console_logs=console, network_logs=network)

    return {
        "plan": plan,
        "validation_result": validation,
        "executed_action_results": executed,
        "evidence_bundle": bundle,
    }
