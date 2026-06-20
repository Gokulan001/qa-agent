from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# SQLite file lives in backend/ — one file, zero setup
DATABASE_URL = "sqlite:///qa_agent.db"

# check_same_thread=False: allow the connection across FastAPI's threads
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
  pass

def init_db() -> None:
  """Create tables if they donts exist. Call once on app startup."""
  # Import models so they register on Base.metadata before create_all
  from app.persistence import models # noqa: F401
  Base.metadata.create_all(bind=engine)