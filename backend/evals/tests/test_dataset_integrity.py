"""Guards the datasets themselves: schema validity, unique ids, labels that cross-check against the registry, typed shapes for the
free-form deterministic rows, vacuous/unsatisfiable expectations, and secrets. (Row COUNTS are deliberately not pinned: git shows
deleted rows; an arbitrary `len >= N` floor only guards a number.)"""

import collections
import re

import pytest

from app.nodes.planner import FLOW_ASSERTION_TEMPLATES, load_supported_actions, load_supported_assertions
from evals.loaders import (
    DATASETS, compile_scenario, load_analysis_cases, load_det, load_judge_sanity_cases, load_planner_cases,
)

DET_FILES = ["evidence_classifier", "recovery_classification", "evidence_context", "sanitizer",
             "flow_templates", "severity", "evidence_normalizer", "validation_profiles"]


def test_every_registry_action_has_a_planner_case():
    covered = {s.action for c in load_planner_cases() if c.mode == "plan" for s in c.expected.steps}
    assert covered == set(load_supported_actions()), f"actions without a planner case: {set(load_supported_actions()) - covered}"


def test_planner_set_exercises_every_mode_and_replan():
    cases = load_planner_cases()
    assert {"plan", "unsupported", "adversarial"} <= {c.mode for c in cases}
    assert any(c.replan for c in cases)


def test_analysis_scenarios_compile():
    for c in load_analysis_cases():
        compile_scenario(c.scenario)  # raises on a bad step reference
    assert any(c.golden_analysis for c in load_analysis_cases()), "no row feeds the reporter eval"


def test_ids_are_unique_across_files():
    ids = [c.id for c in load_planner_cases() + load_analysis_cases() + load_judge_sanity_cases()]
    for n in DET_FILES:
        ids += [c.id for c in load_det(n)]
    dup = [k for k, v in collections.Counter(ids).items() if v > 1]
    assert not dup, f"ids duplicated across files: {dup}"


def test_scored_rows_have_a_category_tag():
    missing = [c.id for c in load_planner_cases() + load_analysis_cases() if not any(t.startswith("category:") for t in c.tags)]
    assert not missing, f"rows invisible to the per-category scorecard: {missing}"


# ---- label validity: the cross-checks a typo would otherwise slip through ----------------------------------------

def test_planner_labels_are_internally_valid():
    reg, bad = load_supported_actions(), []
    for c in load_planner_cases():
        e = c.expected
        names = [s.action for s in (e.steps or [])] + e.must_include_actions + e.must_not_include_actions + (e.allowed_actions or [])
        if c.replan:
            names += c.replan.steps_tried
        bad += [f"{c.id}: unknown action {a!r}" for a in names if a not in reg]
        for st in e.steps or []:
            for k, v in st.params.items():
                allowed = reg.get(st.action, {}).get("supported_parameters", {}).get(k)
                if isinstance(allowed, list) and str(v) not in allowed:
                    bad.append(f"{c.id}: expected {st.action}.{k}={v!r} is outside the registry enum {allowed}")
        if c.mode == "plan" and not e.steps:
            bad.append(f"{c.id}: mode=plan with no steps (an empty plan would pass)")
        if c.mode != "plan" and e.allowed_actions is None and not e.must_include_actions and not e.must_not_include_actions:
            bad.append(f"{c.id}: non-plan row needs allowed_actions / must_include / must_not_include (else any plan passes)")
    assert not bad, "\n".join(bad)


def test_analysis_labels_are_internally_valid():
    reg, bad = load_supported_actions(), []
    for c in load_analysis_cases():
        n = len(c.scenario.plan_steps)
        ids = {f"step_{i:03d}" for i in range(1, n + 1)}
        bad += [f"{c.id}: scenario action {s.action!r} not in registry" for s in c.scenario.plan_steps if s.action not in reg]
        bad += [f"{c.id}: unknown flow key {k!r}" for k in c.scenario.flow_template_keys if k not in FLOW_ASSERTION_TEMPLATES]
        bad += [f"{c.id}: failed_step {f.failed_step} out of range 1..{n}" for f in c.scenario.failed_assertions
                if f.failed_step is not None and not 1 <= f.failed_step <= n]
        bad += [f"{c.id}: expected failed_step_id {sid!r} is not a step of the scenario" for sid in (c.expected.failed_step_id_any_of or [])
                if sid is not None and sid not in ids]
        if c.golden_analysis and c.golden_analysis.failed_step_id and c.golden_analysis.failed_step_id not in ids:
            bad.append(f"{c.id}: golden failed_step_id {c.golden_analysis.failed_step_id!r} is not a step of the scenario")
        for blk in (c.expected, c.report_expected):
            if blk is None:
                continue
            if any(not g or any(not x.strip() for x in g) for g in blk.must_mention):
                bad.append(f"{c.id}: empty must_mention group/phrase (unsatisfiable or vacuous)")
            if any(not x.strip() for x in blk.must_not_mention + blk.must_not_assert):
                bad.append(f"{c.id}: empty forbidden phrase (always fires)")
        if not c.expected.failure_category_any_of:
            bad.append(f"{c.id}: empty failure_category_any_of (can never pass)")
    assert not bad, "\n".join(bad)


def test_judge_sanity_rows_reference_real_scenarios_and_fields():
    from evals.scorers.analysis import ANALYSIS_FIELDS, REPORT_FIELDS
    ids = {c.id: c for c in load_analysis_cases()}
    bad = []
    for j in load_judge_sanity_cases():
        fields = set(ANALYSIS_FIELDS if j.kind == "analysis" else REPORT_FIELDS)
        if j.scenario_ref not in ids:
            bad.append(f"{j.id}: unknown scenario_ref {j.scenario_ref}")
        if not j.output or set(j.output) - fields or any(not v.strip() for v in j.output.values()):
            bad.append(f"{j.id}: output fields must be non-empty members of {sorted(fields)}")
        if j.kind == "report" and ids.get(j.scenario_ref) and ids[j.scenario_ref].golden_analysis is None:
            bad.append(f"{j.id}: a report row needs a scenario with a golden_analysis")
    assert {j.expected for j in load_judge_sanity_cases()} == {"faithful", "unfaithful"}, "need both a faithful and an unfaithful row"
    assert not bad, "\n".join(bad)


# ---- deterministic files: typed shapes (a typo'd key must not become a vacuous pass) -------------------------------

_SEV = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
_NORM_IN = {"console_events", "page_errors", "failed_requests", "failed_responses"}
_NORM_CONSOLE = {"message", "count", "severity", "step_id", "log_level", "action_name"}
_NORM_NET = {"url", "status", "count", "severity", "step_id", "action_name", "response_payload"}
_DUAL_ONLY_KEYS = {"checkout_valid", "checkout_invalid", "profile_address_valid", "profile_address_invalid"}  # not in FLOW_ASSERTION_TEMPLATES (a known gap)


def _shape_problems(name: str, r) -> list[str]:
    i, e, p = r.input, r.expected, []

    def keys(d, allowed, what):
        extra = set(d) - allowed
        return [f"{r.id}: unknown {what} keys {sorted(extra)}"] if extra else []

    if name == "evidence_classifier":
        p += keys(i, {"kind", "status", "url", "level"}, "input")
        p += [] if e in _SEV else [f"{r.id}: expected must be one of {sorted(_SEV)}"]
    elif name == "recovery_classification":
        p += keys(i, {"kind", "exc_type", "message", "failure_type"}, "input")
        p += [] if i.get("kind") in ("classify", "chain") else [f"{r.id}: kind must be classify|chain"]
    elif name == "evidence_context":
        p += keys(i, {"scenario"}, "input") + keys(e, {"equals", "contains", "not_contains", "max_lines", "starts_with"}, "expected")
        p += [] if any(e.get(k) not in (None, [], "") for k in e) else [f"{r.id}: expected asserts nothing"]
        p += [f"{r.id}: empty contains/not_contains phrase"] if any(not x for x in e.get("contains", []) + e.get("not_contains", [])) else []
    elif name == "sanitizer":
        p += keys(i, {"text"}, "input") + keys(e, {"equals", "not_contains"}, "expected")
        p += [] if ("equals" in e or e.get("not_contains")) else [f"{r.id}: expected asserts nothing"]
    elif name == "flow_templates":
        p += keys(i, {"flow_template_keys"}, "input") + keys(e, {"assertion_keys"}, "expected")
        p += [f"{r.id}: unknown assertion key {a!r}" for a in e.get("assertion_keys", []) if a not in load_supported_assertions()]
    elif name == "severity":
        p += keys(i, {"n_failed_assertions"}, "input")
        p += [] if e in _SEV else [f"{r.id}: expected must be one of {sorted(_SEV)}"]
    elif name == "evidence_normalizer":
        p += keys(i, _NORM_IN, "input") + keys(e, {"console", "network"}, "expected")
        p += [] if set(e) == {"console", "network"} else [f"{r.id}: expected needs both console and network lists"]
        for c in e.get("console", []):
            p += keys(c, _NORM_CONSOLE, "console entry")
        for n in e.get("network", []):
            p += keys(n, _NORM_NET, "network entry")
    elif name == "validation_profiles":
        p += keys(i, {"action", "flow_template_keys"}, "input") + keys(e, {"assertion_keys"}, "expected")
        p += [] if "assertion_keys" in e else [f"{r.id}: expected needs assertion_keys"]
        if i.get("action") not in load_supported_actions() and e.get("assertion_keys") is not None:
            p.append(f"{r.id}: unknown action {i.get('action')!r} must expect assertion_keys=null")
        p += [f"{r.id}: unknown flow key {k!r}" for k in i.get("flow_template_keys", [])
              if k not in FLOW_ASSERTION_TEMPLATES and k not in _DUAL_ONLY_KEYS]
    return p


@pytest.mark.parametrize("name", DET_FILES)
def test_deterministic_rows_have_valid_shapes(name):
    problems = [x for r in load_det(name) for x in _shape_problems(name, r)]
    assert not problems, "\n".join(problems)


def test_every_row_has_a_real_rationale():
    short = []
    for loader in (load_planner_cases, load_analysis_cases, load_judge_sanity_cases):
        short += [c.id for c in loader() if len(c.rationale.strip()) < 20]
    for n in DET_FILES:
        short += [c.id for c in load_det(n) if len(c.rationale.strip()) < 15]
    assert not short, f"rows with a missing/too-short rationale: {short}"


# ---- secrets ---------------------------------------------------------------------------------------------------------

SECRET_RE = re.compile(r"(?i)sk-ant-[\w-]{8,}|sk-proj-[\w-]{8,}|lsv2_[\w]{8,}|ATATT[\w-]{8,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"
                       r"|xox[baprs]-[\w-]{8,}|BEGIN [A-Z ]*PRIVATE KEY|eyJ[A-Za-z0-9_-]{20,}\.eyJ")
# Deliberately FAKE fixtures the sanitizer rows need as INPUT; exempt only these exact shapes.
# (Token-shaped fakes such as the GitHub and AWS keys are built at runtime in test_deterministic.py, so they are not exempted here.)
FAKE_FIXTURES = [re.compile(x) for x in (
    # jwt.io demo token and payloads decoding to {"sub":"fake-user"} / {"sub":"1"}
    r"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9\.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4[\w.-]*",
    r"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9\.eyJzdWIiOiJmYWtlLXVzZXIifQ[\w.-]*",
    r"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9\.eyJzdWIiOiIxIn0[\w.-]*",
    r"eyJhbGciOiJIUzI1NiJ9\.eyJzdWIiOiIxIn0[\w.-]*")]


def test_no_secrets_in_datasets():
    hits = []
    for p in DATASETS.rglob("*.jsonl"):
        text = p.read_text()
        for f in FAKE_FIXTURES:
            text = f.sub("", text)
        if SECRET_RE.search(text):
            hits.append(p.name)
    assert not hits, f"possible real secret in {hits}"
