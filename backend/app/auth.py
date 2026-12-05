import hmac
import os

from dotenv import load_dotenv
from fastapi import HTTPException, Request

load_dotenv()

# Reachable without a key, so a load balancer or uptime check can ask "are you alive". It returns no data.
PUBLIC_PATHS = frozenset({"/health"})


def configured_key() -> str | None:
  """The API key from QA_API_KEY, or None when it is not set (authentication off, for local use)."""
  return os.getenv("QA_API_KEY", "").strip() or None


async def require_api_key(request: Request) -> None:
  """FastAPI dependency for the whole app: every route except PUBLIC_PATHS needs the X-API-Key header.
  The key is sent in a header, never in the URL, so it does not end up in access logs or browser history."""
  key = configured_key()
  if key is None or request.url.path in PUBLIC_PATHS:
    return
  supplied = request.headers.get("x-api-key", "")
  # compare_digest takes the same time wherever the strings differ, so the key cannot be guessed from response times
  if not hmac.compare_digest(supplied.encode(), key.encode()):
    raise HTTPException(status_code=401, detail="Missing or wrong API key")
