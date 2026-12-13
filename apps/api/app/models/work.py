import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models._types import Json, ts, uuid_pk


class Draft(Base):
    __tablename__ = "drafts"
    __table_args__ = (UniqueConstraint("user_id", "task_id"), {"schema": "workspace"})

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("identity.users.id"))
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courses.tasks.id"))
    code: Mapped[str] = mapped_column(Text)
    rev: Mapped[int] = mapped_column(Integer, default=1)
    saved_at: Mapped[datetime] = ts()


class TestRun(Base):
    __test__ = False  # keeps pytest from collecting the model
    __tablename__ = "test_runs"
    __table_args__ = {"schema": "workspace"}

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("identity.users.id"))
    task_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courses.task_versions.id"))
    code_sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20))
    passed: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    results: Mapped[list] = mapped_column(Json, default=list)
    output: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime] = ts()
    finished_at: Mapped[datetime | None] = ts(nullable=True)


class Submission(Base):
    """Pins code + task version (and through it the rubric version), NFR-06."""

    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("user_id", "task_version_id", "attempt_no"), {"schema": "submissions"})

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("identity.users.id"))
    task_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courses.task_versions.id"))
    attempt_no: Mapped[int] = mapped_column(Integer)
    filename: Mapped[str] = mapped_column(String(120), default="search.py")
    code: Mapped[str] = mapped_column(Text)
    code_sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued | in_review | released
    created_at: Mapped[datetime] = ts()
