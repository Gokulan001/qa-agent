import pytest


def gap_param(case, *, strict: bool, **kw):
    """pytest.param for a dataset case; known_gap cases become xfail so the gap stays
    visible and a fix surfaces as XPASS.

    raises=AssertionError: a harness bug (KeyError/TypeError/...) is NOT mistaken for the documented gap.
    strict=True  (deterministic tiers): a fix FAILS the suite until the dataset is updated.
    strict=False (LLM tiers): non-deterministic, so an XPASS is only a signal.
    """
    marks = list(kw.pop("marks", []))
    if case.known_gap:
        marks.append(pytest.mark.xfail(reason=f"KNOWN GAP: {case.known_gap}", strict=strict, raises=AssertionError))
    return pytest.param(case, id=case.id, marks=marks)
