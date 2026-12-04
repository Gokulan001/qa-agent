"""The browser session must always be closed: a crash anywhere in the executor must not leave Chromium or the driver running."""

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.models.schemas import PlannedActionStep, TestExecutionPlan as Plan
from app.nodes import executor as executor_module  # module import: pytest would try to collect `test_executor_node`


class _Resource:
    """Stands in for a Playwright context / browser / driver; records the order it was closed in."""

    def __init__(self, name: str, closed: list, fail: bool = False):
        self.name, self.closed, self.fail = name, closed, fail

    async def _shutdown(self):
        self.closed.append(self.name)
        if self.fail:
            raise RuntimeError(f"{self.name} is already dead")

    close = _shutdown
    stop = _shutdown


def _session(closed: list, **fail) -> dict:
    return {
        "playwright": _Resource("playwright", closed, fail.get("playwright", False)),
        "browser": _Resource("browser", closed, fail.get("browser", False)),
        "context": _Resource("context", closed, fail.get("context", False)),
        "page": MagicMock(),
    }


def _state() -> dict:
    step = PlannedActionStep(step_id="step_001", sequence_number=1, action_name="navigate_to_menu",
                             action_description="x", parameters=[], expected_result="x")
    plan = Plan(plan_id="p", test_goal="g", planned_steps=[step], created_at=__import__("datetime").datetime(2026, 1, 1))
    return {"run_id": "run_cleanup", "active_execution_plan": plan}


def _wire(monkeypatch, closed: list, sequence) -> None:
    async def fake_initialize():
        return _session(closed)

    monkeypatch.setattr(executor_module, "initialize_browser_session", fake_initialize)
    monkeypatch.setattr(executor_module, "register_observability_listeners", lambda **kwargs: None)
    monkeypatch.setattr(executor_module, "execute_action_sequence", sequence)


def test_browser_is_closed_when_the_executor_crashes_mid_run(monkeypatch):
    closed = []

    async def crash(**kwargs):
        raise RuntimeError("something broke while running the steps")

    _wire(monkeypatch, closed, crash)

    with pytest.raises(RuntimeError, match="something broke"):
        asyncio.run(executor_module.test_executor_node(_state()))

    assert closed == ["context", "browser", "playwright"]


def test_browser_is_closed_exactly_once_on_a_normal_run(monkeypatch):
    closed = []

    async def finish(**kwargs):
        return [], [], []

    _wire(monkeypatch, closed, finish)

    result = asyncio.run(executor_module.test_executor_node(_state()))

    assert result["active_page"] is None
    assert closed == ["context", "browser", "playwright"]


def test_one_failing_close_does_not_leak_the_rest():
    closed = []

    asyncio.run(executor_module.finalize_browser_session(**{
        key: value for key, value in _session(closed, context=True, browser=True).items() if key != "page"
    }))

    assert closed == ["context", "browser", "playwright"]  # the driver is still stopped


def test_a_failed_cleanup_never_replaces_the_original_error(monkeypatch):
    closed = []

    async def fake_initialize():
        return _session(closed, browser=True)

    async def crash(**kwargs):
        raise RuntimeError("the real problem")

    monkeypatch.setattr(executor_module, "initialize_browser_session", fake_initialize)
    monkeypatch.setattr(executor_module, "register_observability_listeners", lambda **kwargs: None)
    monkeypatch.setattr(executor_module, "execute_action_sequence", crash)

    with pytest.raises(RuntimeError, match="the real problem"):
        asyncio.run(executor_module.test_executor_node(_state()))


def test_a_half_started_browser_is_cleaned_up_when_startup_fails(monkeypatch):
    closed = []
    driver = _Resource("playwright", closed)
    browser = _Resource("browser", closed)

    async def new_context():
        raise RuntimeError("could not create a context")

    browser.new_context = new_context

    async def launch(**kwargs):
        return browser

    driver.chromium = SimpleNamespace(launch=launch)

    class _Starter:
        async def start(self):
            return driver

    monkeypatch.setattr(executor_module, "async_playwright", lambda: _Starter())

    with pytest.raises(RuntimeError, match="could not create a context"):
        asyncio.run(executor_module.initialize_browser_session())

    assert closed == ["browser", "playwright"]
