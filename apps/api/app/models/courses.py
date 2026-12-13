import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models._types import Json, ts, uuid_pk


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "identity"}

    id: Mapped[uuid.UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(String(200), unique=True)
    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))  # learner | advisor
    created_at: Mapped[datetime] = ts()


class Module(Base):
    __tablename__ = "modules"
    __table_args__ = (UniqueConstraint("position"), {"schema": "courses"})

    id: Mapped[uuid.UUID] = uuid_pk()
    key: Mapped[str] = mapped_column(String(20), unique=True)
    position: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = {"schema": "courses"}

    id: Mapped[uuid.UUID] = uuid_pk()
    module_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courses.modules.id"))
    key: Mapped[str] = mapped_column(String(80), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(20), default="graded")


class TaskVersion(Base):
    """Immutable once published (COURSE-07). Submissions pin one of these."""

    __tablename__ = "task_versions"
    __table_args__ = (UniqueConstraint("task_id", "version"), {"schema": "courses"})

    id: Mapped[uuid.UUID] = uuid_pk()
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courses.tasks.id"))
    version: Mapped[int] = mapped_column(Integer)
    rubric_version: Mapped[str] = mapped_column(String(40))
    content: Mapped[dict] = mapped_column(Json)
    starter_code: Mapped[str] = mapped_column(Text, default="")
    visible_tests: Mapped[dict] = mapped_column(Json, default=dict)
    hidden_tests: Mapped[dict] = mapped_column(Json, default=dict)
    published_at: Mapped[datetime] = ts()


class TaskProgress(Base):
    __tablename__ = "task_progress"
    __table_args__ = (UniqueConstraint("user_id", "task_id"), {"schema": "progress"})

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("identity.users.id"))
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courses.tasks.id"))
    status: Mapped[str] = mapped_column(String(20), default="started")  # started | passed
    started_at: Mapped[datetime] = ts()
    passed_at: Mapped[datetime | None] = ts(nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)


class SkillScore(Base):
    __tablename__ = "skill_scores"
    __table_args__ = (UniqueConstraint("user_id", "skill"), {"schema": "progress"})

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("identity.users.id"))
    skill: Mapped[str] = mapped_column(String(80))
    level: Mapped[int] = mapped_column(Integer)
    # Level at the diagnostic, so reports can show how far someone has come.
    baseline: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(20), default="diagnostic")
    measured_at: Mapped[datetime] = ts()
