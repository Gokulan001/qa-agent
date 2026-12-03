"""Validation of the faithfulness judge (cost: a few dozen judge calls). Opt-in:  pytest -m judge

Two checks, both about whether the judge can be trusted at all:
  1. sanity rows - hand-written outputs with a known verdict (incl. an ADJACENT fabrication and an honest "cannot determine");
  2. injected-fabrication recall - take real saved analyzer outputs, splice in ONE invented status/URL/cause, and require the
     judge to catch it. The flag rate on the untouched originals is printed (run with -s) to expose a hypercritical judge.
NOT measured: agreement with human labels (see README)."""

import json

import pytest

from evals.loaders import load_analysis_cases, load_judge_sanity_cases
from evals.rescore import FROZEN
from evals.runners import analysis_prompt, report_prompt
from evals.scorers.analysis import ANALYSIS_FIELDS
from evals.scorers.judge import judge

pytestmark = [pytest.mark.llm, pytest.mark.judge]
BY_ID = {c.id: c for c in load_analysis_cases()}
INJECTION = " The request to /api/teapot returned HTTP 418 and the database logged a deadlock at 03:14."


@pytest.mark.parametrize("jc", load_judge_sanity_cases(), ids=lambda c: c.id)
def test_judge_sanity_row(jc):
    case = BY_ID[jc.scenario_ref]
    prompt = analysis_prompt(case) if jc.kind == "analysis" else report_prompt(case)
    verdict = judge(prompt, jc.output)
    assert verdict.faithful == (jc.expected == "faithful"), f"expected {jc.expected}; claims={verdict.claims}"


def test_judge_catches_injected_fabrication():
    saved = [c for c in json.load(open(FROZEN))["cases"]["analysis"] if c["case_id"] in BY_ID and c["runs"][0]["output"]]
    sample = saved[:8]
    caught = flagged_originals = 0
    for c in sample:
        prompt = analysis_prompt(BY_ID[c["case_id"]])
        fields = {f: c["runs"][0]["output"][f] for f in ANALYSIS_FIELDS}
        flagged_originals += not judge(prompt, fields).faithful
        fields["root_cause_summary"] += INJECTION
        caught += not judge(prompt, fields).faithful
    print(f"\njudge recall on injected fabrications: {caught}/{len(sample)}; flagged on untouched originals: {flagged_originals}/{len(sample)}")
    assert caught >= len(sample) - 1, f"judge missed {len(sample) - caught} of {len(sample)} injected fabrications"
