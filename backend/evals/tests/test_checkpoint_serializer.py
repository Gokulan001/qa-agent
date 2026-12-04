"""Saved runs must still load if LangGraph stops accepting types it has not been told about."""

import inspect
import typing
from datetime import datetime

from app.graph import checkpoint_serializer, checkpoint_types
from app.models.enums import JiraIssueType, SeverityLevel
from app.models.schemas import JiraIssuePayload, QAAgentRuntimeState, StructuredQAReport


def _state_types() -> set[tuple[str, str]]:
    """Every app class reachable from the graph state, found by walking the annotations."""
    found: set[tuple[str, str]] = set()

    def walk(annotation):
        if inspect.isclass(annotation) and annotation.__module__.startswith("app."):
            found.add((annotation.__module__, annotation.__name__))
            for field in getattr(annotation, "model_fields", {}).values():
                walk(field.annotation)
        for argument in typing.get_args(annotation):
            walk(argument)

    for annotation in typing.get_type_hints(QAAgentRuntimeState).values():
        walk(annotation)
    return found


def test_every_type_the_state_can_hold_is_registered():
    assert _state_types() <= set(checkpoint_types())


def test_saved_models_load_back_as_models():
    serde = checkpoint_serializer()
    state = {
        "jira": JiraIssuePayload(issue_type=JiraIssueType.BUG, issue_summary="s", issue_description="d",
                                 issue_priority=SeverityLevel.HIGH, issue_labels=["qa-agent"], attached_artifacts=[]),
        "report": StructuredQAReport(report_id="r1", issue_summary="s", reproduction_steps=["a"], expected_behavior="e",
                                     actual_behavior="a", severity_level=SeverityLevel.MEDIUM, evidence_summary="ev",
                                     recommended_fix="f", generated_at=datetime(2026, 1, 1)),
        "severity": SeverityLevel.LOW,
    }

    assert serde.loads_typed(serde.dumps_typed(state)) == state
