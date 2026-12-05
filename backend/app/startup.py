import asyncio
import os
import time
from contextlib import asynccontextmanager

from dotenv import load_dotenv

from app.auth import configured_key
from app.persistence.database import POSTGRES_CONNECT_OPTIONS, POSTGRES_URL

load_dotenv()

# Any fixed number; every backend that uses the same database asks for this same lock.
INSTANCE_LOCK_KEY = 7351001
# How long a starting backend waits for the previous one to let go (a deploy briefly runs both).
INSTANCE_LOCK_WAIT_SECONDS = float(os.getenv("INSTANCE_LOCK_WAIT_SECONDS", "30"))


def check_production_config() -> None:
  """With APP_ENV=production, refuse to start in a state that is unsafe on the internet or would lose data.
  Anywhere else (local development, tests) a missing key only produces a warning."""
  production = os.getenv("APP_ENV", "").lower() == "production"
  missing = []
  if not configured_key():
    if production:
      missing.append("QA_API_KEY (the API would be open to anyone)")
    else:
      print("[Startup] WARNING: QA_API_KEY is not set, so the API is open to anyone who can reach it")
  if production and not POSTGRES_URL:
    missing.append("DATABASE_URL (run history and paused reviews would be lost whenever the container stops)")
  if missing:
    raise RuntimeError("Refusing to start with APP_ENV=production. Missing: " + "; ".join(missing))


@asynccontextmanager
async def single_instance_guard():
  """Only one backend may use a database at a time.

  Live runs, the SSE streams and the 'is a retry already in progress' checks are kept in this process's memory,
  and the startup sweep marks every RUNNING run as an Agent error. A second backend on the same database would
  therefore break the first one's runs. This holds a Postgres advisory lock for as long as the backend lives; a
  second backend waits briefly for it, then stops with a clear message. The lock is released by Postgres as soon
  as the holder's connection closes, even if the holder crashed. SQLite (local) is single-process anyway."""
  if not POSTGRES_URL:
    yield
    return

  import psycopg

  # Keepalives stop an idle connection from being dropped by the network, which would silently free the lock
  conn = await psycopg.AsyncConnection.connect(POSTGRES_URL, autocommit=True, **POSTGRES_CONNECT_OPTIONS)
  try:
    deadline = time.monotonic() + INSTANCE_LOCK_WAIT_SECONDS
    while True:
      row = await (await conn.execute("SELECT pg_try_advisory_lock(%s)", (INSTANCE_LOCK_KEY,))).fetchone()
      if row[0]:
        break
      if time.monotonic() >= deadline:
        raise RuntimeError(
          "Another QA Agent backend is already running against this database, and only one is supported. "
          "Stop it (or set the service's desired count to 1) and start this one again."
        )
      await asyncio.sleep(2)
    print("[Startup] Single-instance lock acquired")
    yield
  finally:
    await conn.close()
