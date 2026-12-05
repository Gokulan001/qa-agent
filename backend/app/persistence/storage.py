"""Screenshot storage: a private Supabase Storage bucket when configured, local files otherwise.

A stored file_path is either a local path or "supabase:<object name>". Old local paths keep working."""
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

SCREENSHOTS_DIR = Path("screenshots")
REMOTE_PREFIX = "supabase:"
TIMEOUT_SECONDS = 15.0


def _config() -> tuple[str, str, str] | None:
  url, key, bucket = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_KEY"), os.getenv("SUPABASE_BUCKET")
  if not (url and key and bucket):
    return None
  return url.rstrip("/"), key, bucket


def is_remote(file_path: str) -> bool:
  return file_path.startswith(REMOTE_PREFIX)


def _headers(key: str) -> dict:
  return {"apikey": key, "Authorization": f"Bearer {key}"}


async def save_screenshot(png: bytes, filename: str) -> str:
  """Store the image and return the file_path to record. If the upload fails the image is kept on local disk."""
  config = _config()
  if config:
    url, key, bucket = config
    try:
      async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        response = await client.post(
          f"{url}/storage/v1/object/{bucket}/{filename}",
          headers={**_headers(key), "Content-Type": "image/png", "x-upsert": "true"},
          content=png,
        )
        response.raise_for_status()
      return REMOTE_PREFIX + filename
    except Exception as error:
      print(f"[Storage] Upload failed for {filename}, keeping it on local disk: {error}")

  SCREENSHOTS_DIR.mkdir(exist_ok=True)
  path = SCREENSHOTS_DIR / filename
  path.write_bytes(png)
  return str(path)


def load_screenshot(file_path: str) -> bytes | None:
  """The image bytes, or None if it cannot be found. Blocking, so call it from a thread in async code."""
  if is_remote(file_path):
    config = _config()
    if not config:
      return None
    url, key, bucket = config
    try:
      response = httpx.get(
        f"{url}/storage/v1/object/{bucket}/{file_path[len(REMOTE_PREFIX):]}",
        headers=_headers(key), timeout=TIMEOUT_SECONDS,
      )
      response.raise_for_status()
      return response.content
    except Exception as error:
      print(f"[Storage] Could not download {file_path}: {error}")
      return None

  path = Path(file_path)
  return path.read_bytes() if path.exists() else None
