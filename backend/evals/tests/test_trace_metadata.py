"""Each run's trace is named and tagged by what started it, and carries the run id."""

import asyncio
from types import SimpleNamespace

import pytest

from app import service


class _Graph:
    def __init__(self):
        self.configs = []

    async def ainvoke(self, payload, config=None):
        self.configs.append(config)

    async def aget_state(self, config):
        return SimpleNamespace(next=(), values={})


def _config_used(monkeypatch, **kwargs) -> dict:
    graph = _Graph()
    monkeypatch.setattr(service, "get_graph", lambda: graph)
    monkeypatch.setattr(service, "finalize_run", lambda run_id, **finalize_kwargs: None)
    monkeypatch.setattr(service, "close_channel", lambda run_id: None)
    asyncio.run(service._run_graph(run_id="r1", **kwargs))
    return graph.configs[0]


def test_a_new_run_is_tagged_as_a_start_and_keeps_its_demo_scenario(monkeypatch):
    config = _config_used(monkeypatch, payload={"user_instruction": "x", "demo_scenario": "CHECKOUT_FAILURE"}, is_resume=False)

    assert config["configurable"] == {"thread_id": "r1"}
    assert config["run_name"] == "qa-run:start" and config["tags"] == ["start"]
    assert config["metadata"] == {"run_id": "r1", "trigger": "start", "demo_scenario": "CHECKOUT_FAILURE"}


def test_a_start_without_a_demo_scenario_has_no_demo_metadata(monkeypatch):
    config = _config_used(monkeypatch, payload={"user_instruction": "x", "demo_scenario": None}, is_resume=False)
    assert config["metadata"] == {"run_id": "r1", "trigger": "start"}


@pytest.mark.parametrize("kwargs, trigger", [
    ({"payload": {"action": "APPROVED"}, "is_resume": True, "trigger": "decision"}, "decision"),
    ({"payload": None, "is_resume": True, "from_checkpoint": True, "trigger": "retry"}, "retry"),
    ({"payload": None, "is_resume": True, "from_checkpoint": True, "trigger": "replay"}, "replay"),
])
def test_other_entry_points_are_tagged_by_what_started_them(monkeypatch, kwargs, trigger):
    config = _config_used(monkeypatch, **kwargs)

    assert config["run_name"] == f"qa-run:{trigger}" and config["tags"] == [trigger]
    assert config["metadata"] == {"run_id": "r1", "trigger": trigger}


def test_a_review_decision_is_scheduled_with_the_decision_trigger(monkeypatch):
    scheduled = []
    monkeypatch.setattr(service, "create_channel", lambda run_id: None)
    monkeypatch.setattr(service, "_run_graph", lambda *args, **kwargs: (args, kwargs))
    monkeypatch.setattr(service, "_schedule", scheduled.append)

    service.resume_run("r1", {"action": "APPROVED"})

    assert scheduled == [(("r1", {"action": "APPROVED"}), {"is_resume": True, "trigger": "decision"})]
