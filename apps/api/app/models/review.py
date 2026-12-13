import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models._types import Json, ts, uuid_pk


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = {"schema": "review"}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.runs.id"), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | approved
    summary: Mapped[str] = mapped_column(Text, default="")
    scores: Mapped[list] = mapped_column(Json, default=list)
    practice_task: Mapped[dict | None] = mapped_column(Json, nullable=True)
    rubric_version: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = ts()
    approved_at: Mapped[datetime | None] = ts(nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("identity.users.id"), nullable=True)


class FeedbackItem(Base):
    __tablename__ = "feedback_items"
    __table_args__ = {"schema": "review"}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("review.reports.id", ondelete="CASCADE"), index=True)
    finding_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assessment.findings.id"), nullable=True)
    criterion_id: Mapped[str] = mapped_column(String(60))
    file: Mapped[str] = mapped_column(String(200))
    line: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    original_text: Mapped[str] = mapped_column(Text)
    fix_hint: Mapped[str] = mapped_column(Text, default="")
    position: Mapped[int] = mapped_column(Integer, default=0)


class AdvisorDecision(Base):
    """Append-only audit of what the advisor did (REVIEW-05)."""

    __tablename__ = "advisor_decisions"
    __table_args__ = {"schema": "review"}

    id: Mapped[uuid.UUID] = uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.runs.id"), index=True)
    report_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("review.reports.id"), nullable=True)
    advisor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("identity.users.id"))
    action: Mapped[str] = mapped_column(String(30))  # approve | modify_feedback | request_verification | retry_agent
    note: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict] = mapped_column(Json, default=dict)
    created_at: Mapped[datetime] = ts()


class SkillReport(Base):
    """A write-up of what a learner can do, drafted from their data and signed off by the advisor."""

    __tablename__ = "skill_reports"
    __table_args__ = {"schema": "review"}

    id: Mapped[uuid.UUID] = uuid_pk()
    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("identity.users.id"), index=True)
    advisor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("identity.users.id"))
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | shared
    summary: Mapped[str] = mapped_column(Text, default="")
    advisor_note: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict] = mapped_column(Json, default=dict)
    created_at: Mapped[datetime] = ts()
    shared_at: Mapped[datetime | None] = ts(nullable=True)
