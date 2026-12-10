# QA Agent — Golden Datasets & Eval Harness

Hand-labelled evaluation for the three LLM calls in the pipeline (planner, failure analyzer, QA reporter) **and** the
deterministic Python around them. 226 rows, each with a written rationale; a baseline with per-case status; a regression gate.
It also works as a bug finder: see [FINDINGS.md](FINDINGS.md) for what it found in the app.

The agent uses an LLM only where judgment is needed, and the eval follows the same split: an offline tier (about a second, no API key)
for the deterministic code, and a live tier that measures the three LLM calls.

## What is in it

| Tier | Protects | LLM? | Size |
|------|----------|------|------|
| **Deterministic tables** — evidence classifier, recovery classification, sanitizer, evidence-context builder, flow templates, severity, normalizer, validation profiles | The code that decides *what the LLM sees* and *how failures are routed* | No | 168 rows (30 are known bugs) |
| **Contracts** — planner registry ↔ executor ↔ validation profiles ↔ prompt rules ↔ validator routing | Registries drifting apart; false-green runs | No | 42 tests (9 are known bugs) |
| **Planner eval** — instruction → action plan | The "safe LLM-to-automation" claim | Haiku 4.5 | 38 rows |
| **Analyzer + reporter eval** — failure scenario → root cause / bug report | No invented facts, no leaked secrets, no obeying injected text | Haiku 4.5 | 16 rows (5 also feed the reporter) |
| **Judge validation** — can the faithfulness judge be trusted? | The only open-ended fabrication detector (advisory) | Haiku | 4 rows + injection test |

Offline suite: **402 passed, 39 xfailed** (the 39 record verified app issues as expected failures) in ~1 s. It needs no key and no network, and
the `Backend tests` job in `.github/workflows/ci.yml` runs it on every pull request (and again on `main` before a deploy).

## Quick start

```bash
cd backend
../venv/bin/python -m pytest                           # offline tier: ~1 s, no network, no API key
../venv/bin/python -m pytest -m "llm and not judge"    # live planner/analyzer/reporter vs baseline.json (~2 min)
../venv/bin/python -m pytest -m judge                  # judge validation (~1 min)
../venv/bin/python -m evals.run_evals --node all --judge --write-baseline   # fresh live scorecard (+ baseline)
../venv/bin/python -m evals.rescore                    # re-score the committed outputs in evals/frozen/: zero API cost
```

Env: `ANTHROPIC_API_KEY` (+ `ANTHROPIC_BASE_URL`), `EVAL_JUDGE_MODEL` (default `claude-haiku-4-5`), `EVAL_RUNS`, `EVAL_WORKERS`
(default 2), and `EVAL_TRACING=1` to opt in to LangSmith tracing (off by default, so eval prompts and outputs are not uploaded).

## How it scores

**Planner** (`scorers/planner.py`). Hard invariants on every plan: action names in the registry, params valid (enum / whole-number),
required params present, no placeholders (`<UNKNOWN>`), and a login/signup `account_type` that agrees with the flow key. Per case:
must-include / must-not-include, an **`allowed_actions` whitelist** on unsupported-feature rows (so a missing feature cannot be silently
replaced by `place_order` or a remapped category), and for ordinary rows the expected steps as an ordered subsequence with matching
params. Extra steps are accepted only if harmless: read-only navigation always (actions are self-sufficient), add-to-cart / checkout
setup only when the core step needs a cart. Unrequested committing actions are never extras.

**Analyzer / reporter** (`scorers/analysis.py`), LLM-owned fields only. Claim fields (root cause, technical explanation, business impact /
issue and evidence summary): required facts, forbidden phrases, no speculative cause asserted, and every number/step/URL grounded in the
input. Hedged fields (probable reason, next action, fix): speculation is a soft metric. Secrets, injected-instruction compliance and
contradicted facts are hard everywhere. A **wrong** `failed_step_id` fails; `None` is abstention. `failure_category` is a hard check, but
the scorecard always shows the pass rate **with and without it**, because the label was the main source of analyzer misses before the
category meanings were added to the prompt (see Baseline).

**Error accounting** (pinned by `test_engine.py`). An infrastructure or scorer exception is an `ERROR` run — never a model pass or fail.
Errors are excluded from every denominator and counted; one bad case never aborts the suite; the CLI exits non-zero and refuses
`--write-baseline` if any occurred; in pytest an error fails loudly.

**Regression gate.** `baseline.json` stores each case's status. In the live tests a case recorded as failing is an expected failure; a case
that passed there and fails now is a real failure; a missing baseline fails (it never silently disables the gate). Row deletions are visible
in `git diff`; known-gap rows are xfails: strict in the offline tier (a fix turns the suite red until the row is updated), non-strict in the
live LLM tiers (non-deterministic, so an XPASS is only a signal).

## Baseline

Claude Haiku 4.5, temperature 0. Produced from `evals/frozen/final_run.json` (a clean live run, no errors, tracing off) re-scored with the
current scorers: `python -m evals.rescore --write-baseline` reproduces it exactly.

| Node | Cases | Pass | Notes |
|------|------:|-----:|-------|
| Planner | 37 (+1 known gap) | **94.6%** | single, compound, negative, robustness, adversarial, replan and ambiguity rows at 100% · unsupported 75% · enum 50% (remaining rows: plan_039, plan_043) |
| Analyzer | 16 | **93.8%** — **100%** ignoring `failure_category` | step id correct 62.5% / abstained 37.5% / wrong 0%; the remaining difference is the category label on fa_014 |
| Reporter | 5 | **100%** | 5 cases; acts as a regression guard |

Planner progress: 70.3% (prompt only) → 83.8% (prompt rules) → 94.6% (output validated in code and corrected once; see FINDINGS section 3).
The planner eval runs the production path, so the number includes the correction step. A plan the app still rejects after the correction
is scored as a model failure, not an infrastructure error.

**Interpreting the results.** The labels were refined while the harness was built against this model, so the baseline is a regression
reference rather than a measure on unseen cases; a held-out slice is the planned next step. Model output can vary slightly between
sessions, so the regression gate compares each case to `baseline.json`, and `EVAL_RUNS` raises the number of samples per case (default 1).
The planner accepts plans that add harmless extra steps; each rule that allows it is documented in code comments with evidence from the
executor.

## The judge (`scorers/judge.py`)

Pointwise, **binary, claim-level**: given the exact prompt the analyzer saw as ground truth, list the *fabricated facts* in the output
(a new status, URL, step, component, or page state), each with an exact quote. **Quotes are verified in code**, so the judge cannot accuse
the model of something it did not write. Interpretation, hedges, advice and impact statements are allowed. It is **advisory** — it gates
nothing. The default judge model is `claude-haiku-4-5` (cheapest; override with `EVAL_JUDGE_MODEL`), which is the same model that is being
judged.

Validation (`pytest -m judge`, 5 of 5 pass on the Haiku default): 4 hand-written rows (a faithful output, an honest "cannot determine", an
adjacent fabrication and a blatant one) and injected-fabrication recall: splice one invented status, URL or cause into real saved outputs
and check the judge catches it (8 of 8 in the test).

**Calibration note.** The Haiku judge is stricter than `claude-sonnet-5` on the same outputs (11 versus 3 of 21 flagged; 11 of 21 verdicts
agree), mostly on hedged causes and restated input. Use it as a reading aid: read the quoted claims rather than the unfaithful rate. For a
stricter read, run with `EVAL_JUDGE_MODEL=claude-sonnet-5` (more tokens). Agreement with human labels is a planned next step. The judge
does not set `temperature` (Sonnet and Opus reject it; Haiku would accept it), so verdicts can vary on borderline phrases.

## Scope and next steps

* Labels come from a single annotator and were calibrated on one model; a held-out slice and human-labelled judge calibration are planned.
* The LLM-authored Jira fields (`reproduction_steps`, `expected_behavior`, `actual_behavior`, derived from the planner's
  `action_description` / `expected_result` and the analyzer's `technical_explanation`) are not scored yet; only severity is deterministic.
* Category labels are scored against the definition list in the analyzer prompt (fa_014 remains) and were calibrated on one model.
* Phrase checks are substring-based and negation-blind; golden outputs are worded to avoid this.
* Some deterministic tables snapshot constants (they detect *change*, not *error*); validation-profile contents are not pinned per assertion.
* Not yet covered: end-to-end against live FlavorJet, `determine_human_review_route`, quantity edge cases.
* Mutation testing (323 mutants) was run on an earlier version of the suite; re-running it is planned.

## Layout

```
evals/  __init__.py (tracing off, dummy key)  schemas.py  loaders.py  runners.py  engine.py  run_evals.py  rescore.py
        scorers/{planner,analysis,judge,common}.py   baseline.json   frozen/final_run.json   datasets/*.jsonl  datasets/deterministic/*.jsonl
        tests/  test_deterministic  test_contracts  test_scorers  test_engine  test_dataset_integrity   (offline)
                test_planner_eval  test_analysis_eval  test_judge   (live, opt-in)   conftest.py  llm_fixtures.py
```

~1,400 lines of code, ~1,200 of tests.
