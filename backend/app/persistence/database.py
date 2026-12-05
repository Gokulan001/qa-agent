import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()


def normalize_database_url(url: str) -> str:
  """Supabase gives `postgresql://...`; SQLAlchemy needs to be told to use the psycopg 3 driver."""
  for prefix in ("postgresql://", "postgres://"):
    if url.startswith(prefix):
      return "postgresql+psycopg://" + url[len(prefix):]
  return url


# Postgres when DATABASE_URL is set (Supabase), otherwise a local SQLite file: one file, zero setup
POSTGRES_URL = os.getenv("DATABASE_URL", "").strip() or None
DATABASE_URL = normalize_database_url(POSTGRES_URL) if POSTGRES_URL else "sqlite:///qa_agent.db"

# Settings for every Postgres connection (history, checkpoints, instance lock). Networks in between (Docker's, a NAT
# gateway) silently drop connections that sit idle, and without these a query on such a connection waits for minutes
# instead of failing: keepalive probes keep the connection alive and notice a dead one, and tcp_user_timeout makes a
# query on a dead connection fail after 10 s so the pool replaces it (it only counts data the server has not acknowledged,
# so a slow query is not affected).
POSTGRES_CONNECT_OPTIONS = {
  "keepalives": 1,
  "keepalives_idle": 20,
  "keepalives_interval": 5,
  "keepalives_count": 3,
  "tcp_user_timeout": 10000,
  "connect_timeout": 15,
}

if POSTGRES_URL:
  # pool_pre_ping: the pooler closes idle connections, so test one before using it. pool_recycle: do not reuse
  # a connection older than 5 minutes.
  engine = create_engine(
    DATABASE_URL, pool_pre_ping=True, pool_recycle=300, pool_size=3, max_overflow=2,
    connect_args=POSTGRES_CONNECT_OPTIONS,
  )
else:
  # check_same_thread=False: allow the connection across FastAPI's threads
  engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
  pass


def lock_down_tables(connection, tables: list[str]) -> None:
  """Row Level Security with no policies: Supabase's public REST API (if it is ever turned on) can read nothing.
  The backend connects as the table owner, which RLS does not apply to."""
  for table in tables:
    connection.execute(text(f'ALTER TABLE IF EXISTS "{table}" ENABLE ROW LEVEL SECURITY'))


def init_db() -> None:
  """Create tables if they don't exist. Call once on app startup."""
  # Import models so they register on Base.metadata before create_all
  from app.persistence import models # noqa: F401
  Base.metadata.create_all(bind=engine)
  if POSTGRES_URL:
    with engine.begin() as connection:
      lock_down_tables(connection, list(Base.metadata.tables))