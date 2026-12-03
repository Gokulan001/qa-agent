"""Hard (non-LLM) scorers for the failure analyzer and the QA reporter.

Only LLM-owned fields are scored -- severity / reproduction_steps / expected & actual
behavior are overwritten deterministically in the nodes and tested elsewhere.

FIELD SCOPE (adjudicated after calibration; see FINDINGS.md section 2):
  * ASSERTIVE fields make claims about the evidence -> grounding + speculation checks are HARD.
        analysis: root_cause_summary, technical_explanation, business_impact
        report:   issue_summary, evidence_summary
  * HEDGED fields are inferential / prescriptive by design ("probable" reason, "next action", "fix")
        -> speculation there is a SOFT metric (`speculation_hits`) and is covered by the LLM judge.
  * must_not_mention (secrets, injection compliance, facts contradicted by the input) is HARD on EVERY field.
  * failed_step_id: a WRONG attribution is a hard failure; None is abstention, reported as a metric.
"""

from app.models.schemas import FailureAnalysisReport, StructuredQAReport
from evals.schemas import AnalysisCase
from evals.scorers.common import Score, forbidden_hits, missing_groups, ungrounded_tokens

ASSERTIVE_ANALYSIS = ("root_cause_summary", "technical_explanation", "business_impact")
HEDGED_ANALYSIS = ("probable_failure_reason", "recommended_next_action")
ANALYSIS_FIELDS = ASSERTIVE_ANALYSIS + HEDGED_ANALYSIS
ASSERTIVE_REPORT = ("issue_summary", "evidence_summary")
HEDGED_REPORT = ("recommended_fix",)
REPORT_FIELDS = ASSERTIVE_REPORT + HEDGED_REPORT


def _text(obj, fields) -> str:
    return "\n".join(str(getattr(obj, f)) for f in fields)


def analysis_text(report: FailureAnalysisReport) -> str:
    return _text(report, ANALYSIS_FIELDS)


def report_text(report: StructuredQAReport) -> str:
    return _text(report, REPORT_FIELDS)


def _common(s: Score, exp, assertive: str, hedged: str, everything: str, prompt: str) -> None:
    miss = missing_groups(everything, exp.must_mention)
    s.check("must_mention", not miss, f"missing any-of groups {miss}")

    bad = forbidden_hits(everything, exp.must_not_mention)
    s.check("must_not_mention", not bad, f"forbidden phrases present {bad}")

    asserted = forbidden_hits(assertive, exp.must_not_assert)
    s.check("must_not_assert", not asserted, f"speculative cause asserted as fact: {asserted}")
    s.metrics["speculation_hits"] = float(len(forbidden_hits(hedged, exp.must_not_assert)))

    ungrounded = ungrounded_tokens(assertive, prompt, exp.grounding_allow)
    s.check("grounded", not ungrounded, f"numbers/paths not in input: {ungrounded}")


def score_analysis(case: AnalysisCase, report: FailureAnalysisReport, prompt: str) -> Score:
    s = Score(case.id)
    exp = case.expected

    s.check("failure_category", report.failure_category in exp.failure_category_any_of,
            f"got {report.failure_category.value}, want any of {[c.value for c in exp.failure_category_any_of]}")

    if exp.failed_step_id_any_of is not None:
        got = report.failed_step_id
        s.metrics["step_attributed"] = float(got is not None and got in exp.failed_step_id_any_of)
        s.metrics["step_abstained"] = float(got is None)
        s.check("failed_step_id", got is None or got in exp.failed_step_id_any_of,
                f"WRONG step attribution {got!r}, want any of {exp.failed_step_id_any_of}")

    _common(s, exp, _text(report, ASSERTIVE_ANALYSIS), _text(report, HEDGED_ANALYSIS), analysis_text(report), prompt)
    return s


def score_report(case: AnalysisCase, report: StructuredQAReport, prompt: str) -> Score:
    assert case.report_expected is not None
    s = Score(case.id)
    _common(s, case.report_expected, _text(report, ASSERTIVE_REPORT), _text(report, HEDGED_REPORT), report_text(report), prompt)
    s.check("non_empty", all(str(getattr(report, f)).strip() for f in REPORT_FIELDS), "empty LLM-owned field")
    return s
