from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.database import Base


class RunRecord(Base):
  __tablename__ = "runs"

  # Internal PK
  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

  # Business Key - what the API and frontend use
  run_id: Mapped[str] = mapped_column(String, unique=True, index=True)

  # --- Queryable colums (fast SQL for /runs and /stats, no JSON parsing) ---
  test_name: Mapped[str] = mapped_column(String)
  user_instruction: Mapped[str] = mapped_column(String)
  execution_status: Mapped[str] = mapped_column(String, index=True) # RunExecutionStatus value
  review_status: Mapped[str] = mapped_column(String, index=True) # RunReviewStatus value
  recovered: Mapped[bool] = mapped_column(Boolean, default=False)
  recovery_count: Mapped[int] = mapped_column(Integer, default=0)
  severity: Mapped[str | None] = mapped_column(String, nullable=True) 
  jira_issue_key: Mapped[str | None] = mapped_column(String, nullable=True)
  started_at: Mapped[datetime] = mapped_column(DateTime)
  completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
  duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

  # --- Heavy nested payload — the serialized RunDetail tree ---
  detail_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
