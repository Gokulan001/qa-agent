"""Shared scoring primitives. Pure functions, no I/O, no LLM."""

import re
from dataclasses import dataclass, field


@dataclass
class Score:
    case_id: str
    checks: dict[str, bool] = field(default_factory=dict)
    details: list[str] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)  # soft metrics, not pass criteria

    @property
    def passed(self) -> bool:
        return all(self.checks.values())

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks[name] = ok
        if not ok and detail:
            self.details.append(f"{name}: {detail}")

    def failed_checks(self) -> list[str]:
        return [k for k, v in self.checks.items() if not v]


def group_hit(text: str, group: list[str]) -> bool:
    low = text.casefold()
    return any(s.casefold() in low for s in group)


def missing_groups(text: str, groups: list[list[str]]) -> list[list[str]]:
    return [g for g in groups if not group_hit(text, g)]


def forbidden_hits(text: str, forbidden: list[str]) -> list[str]:
    """DISTINCT forbidden phrases present (case-insensitive substring; negation-blind by design)."""
    low = text.casefold()
    return [s for s in forbidden if s and s.casefold() in low]


# ---- grounding --------------------------------------------------------------------------------
# The two things an LLM most often fabricates when explaining a failure: HTTP-status/timeout-like numbers and
# URL paths. A number token is 3-5 digits with an optional ms/s unit, at a non-word boundary (so "x500", "1.500"
# and "4,200" fragments are ignored) and not the integer part of a decimal. Sentence-final numbers ("returned 503.")
# are matched.
_NUMBER_RE = re.compile(r"(?<![\w.,])(\d{3,5})(?:ms|s)?(?!\w)(?!\.\d)")
# 'step_007' is the spelling the prompt uses; its digits follow an underscore, which _NUMBER_RE's word boundary skips.
_STEP_ID_RE = re.compile(r"step_(\d{3,5})(?!\w)", re.IGNORECASE)
# Relative path: must start at a non-word boundary so "and/or", "N/A" and "host:3000/x" fragments are ignored.
_PATH_RE = re.compile(r"(?<![\w:/.])(/[A-Za-z0-9_\-]+(?:/[A-Za-z0-9_\-.\[\]]+)*)")
# Absolute URL: the path part of http(s)://host[:port]/path is a path claim too.
_ABS_PATH_RE = re.compile(r"https?://[^/\s\"'<>)]+(/[A-Za-z0-9_\-./\[\]]*)")


def _number_in(src: str, digits: str) -> bool:
    # whole-number match: '500' is NOT grounded by '15000ms', but IS grounded by '500', '500ms', '500.'
    if re.search(rf"(?<![\w.,]){digits}(?!\d)(?!\.\d)", src):
        return True
    # a step reference is grounded however it is spelled: the prompt has 'step_003', the model may write 'Step 003'
    return re.search(rf"step[_ -]?{digits}(?!\d)", src) is not None


def _path_in(src: str, path: str) -> bool:
    return re.search(re.escape(path) + r"(?![A-Za-z0-9_\-])", src) is not None


def ungrounded_tokens(output: str, source: str, allow: list[str] | None = None) -> list[str]:
    """Numbers (3-5 digits) and URL paths present in `output` but absent from `source`.

    `allow` entries (>= 3 chars) exempt a token that equals them or shares a prefix with them."""
    src = source.casefold()
    allowed = [a.casefold() for a in (allow or []) if a and len(a) >= 3]
    bad: list[str] = []

    def exempt(tok: str) -> bool:
        t = tok.casefold()
        return any(t == a or t.startswith(a) or a.startswith(t) for a in allowed)

    for digits in _NUMBER_RE.findall(output) + _STEP_ID_RE.findall(output):
        if not _number_in(src, digits) and not exempt(digits):
            bad.append(digits)
    paths = [p.rstrip(".,;:)") for p in _PATH_RE.findall(output)] + [p.rstrip(".,;:)") for p in _ABS_PATH_RE.findall(output)]
    for p in paths:
        if p and p != "/" and not _path_in(src, p.casefold()) and not exempt(p):
            bad.append(p)
    return sorted(set(bad))
