import re

# Sensitive URL query params — key is preserved, value is redacted
_QUERY_PARAM_PATTERN = re.compile(
    r'((?:token|auth|jwt|api_key|session|sid|password|secret|key)=)[^&\s#]+',
    re.IGNORECASE
)

# Other sensitive string patterns
_OTHER_PATTERNS = [
    # Bearer tokens
    (re.compile(r'(Bearer\s+)[A-Za-z0-9\-._~+/]+=*', re.IGNORECASE), r'\1[REDACTED]'),
    # JWT — three base64url segments
    (re.compile(r'[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}'), '[REDACTED_JWT]'),
    # Basic auth in URLs
    (re.compile(r'(://)([^:@\s]+):([^@\s]+)@'), r'\1[REDACTED]:[REDACTED]@'),
]


def sanitize(text: str | None) -> str | None:
    if not text:
        return text
    result = _QUERY_PARAM_PATTERN.sub(r'\1[REDACTED]', text)
    for pattern, replacement in _OTHER_PATTERNS:
        result = pattern.sub(replacement, result)
    return result
