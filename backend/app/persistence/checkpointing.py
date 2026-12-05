from contextlib import asynccontextmanager

import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.graph import checkpoint_serializer
from app.persistence.database import POSTGRES_CONNECT_OPTIONS, POSTGRES_URL

CHECKPOINT_TABLES = ["checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"]


@asynccontextmanager
async def open_checkpointer():
  """The LangGraph checkpoint saver: Postgres (Supabase) when DATABASE_URL is set, otherwise a local SQLite file."""
  if not POSTGRES_URL:
    async with aiosqlite.connect("checkpoints.db") as conn:
      yield AsyncSqliteSaver(conn, serde=checkpoint_serializer())
    return

  from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
  from psycopg.rows import dict_row
  from psycopg_pool import AsyncConnectionPool

  # autocommit and dict rows are what the saver expects; prepare_threshold=0 because the pooler cannot reuse prepared statements
  pool = AsyncConnectionPool(
    POSTGRES_URL, min_size=1, max_size=4, open=False, check=AsyncConnectionPool.check_connection,
    kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row, **POSTGRES_CONNECT_OPTIONS},
  )
  async with pool:
    saver = AsyncPostgresSaver(pool, serde=checkpoint_serializer())
    await saver.setup()
    async with pool.connection() as conn:
      for table in CHECKPOINT_TABLES:
        await conn.execute(f'ALTER TABLE IF EXISTS "{table}" ENABLE ROW LEVEL SECURITY')
    yield saver
