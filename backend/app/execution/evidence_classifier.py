from app.models.enums import SeverityLevel

# FlavorJet backend API routes — failures here have business impact
BUSINESS_API_PATTERNS = ["/api/"]

# Browser-initiated aborts on navigation — ERR_ABORTED here is expected, not a real failure
NAVIGATION_NOISE_PATTERNS = ["_next/static", "_next/image", "/login", "/signup"]


def _is_business_api(url: str) -> bool:
    return any(pattern in url for pattern in BUSINESS_API_PATTERNS)


def _is_navigation_noise(url: str) -> bool:
    return any(pattern in url for pattern in NAVIGATION_NOISE_PATTERNS)


def classify_console(log_level: str) -> SeverityLevel:
    if log_level in ("pageerror", "error"):
        return SeverityLevel.HIGH
    return SeverityLevel.LOW


def classify_network(status_code: int, request_url: str) -> SeverityLevel:
    is_api = _is_business_api(request_url)

    if _is_navigation_noise(request_url):
        return SeverityLevel.LOW
    
    # Network-level failure — no HTTP response reached
    if status_code == 0:
        return SeverityLevel.CRITICAL if is_api else SeverityLevel.HIGH

    # Server errors
    if status_code >= 500:
        return SeverityLevel.CRITICAL if is_api else SeverityLevel.HIGH

    # Auth / permission failures
    if status_code in (401, 403):
        return SeverityLevel.HIGH

    # Not found
    if status_code == 404:
        return SeverityLevel.HIGH if is_api else SeverityLevel.LOW

    # Other client errors (validation, bad request, etc.)
    if status_code >= 400:
        return SeverityLevel.MEDIUM

    return SeverityLevel.LOW
