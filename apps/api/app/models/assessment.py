import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models._types import Json, ts, uuid_pk


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = {"schema": "assessment"}

    id: Mapped[uuid.UUID] = uuid_pk()
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.submissions.id"))
    # queued | running | awaiting_advisor | approved | failed
    status: Mapped[str] = mapped_column(String(30), default="queued")
    plan: Mapped[list] = mapped_column(Json, default=list)
    round: Mapped[int] = mapped_column(Integer, default=0)
    config: Mapped[dict] = mapped_column(Json, default=dict)
    test_results: Mapped[dict] = mapped_column(Json, default=dict)
    last_event_seq: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = ts()
    started_at: Mapped[datetime | None] = ts(nullable=True)
    finished_at: Mapped[datetime | None] = ts(nullable=True)


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    __table_args__ = {"schema": "assessment"}

    id: Mapped[uuid.UUID] = uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.runs.id"), index=True)
    agent_id: Mapped[str] = mapped_column(String(40))
    round: Mapped[int] = mapped_column(Integer, default=0)
    # pending | running | waiting | completed | failed | skipped | cancelled | retrying
    status: Mapped[str] = mapped_column(String(20), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    started_at: Mapped[datetime] = ts()
    ended_at: Mapped[datetime | None] = ts(nullable=True)
    last_progress: Mapped[str | None] = mapped_column(Text, nullable=True)
    findings_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[dict | None] = mapped_column(Json, nullable=True)
    log: Mapped[list] = mapped_column(Json, default=list)


class Evidence(Base):
    """Observed facts only: tool output, code excerpts. Never written by an LLM (EXEC-06)."""

    __tablename__ = "evidence"
    __table_args__ = {"schema": "assessment"}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.runs.id"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    source_tool: Mapped[str] = mapped_column(String(80))
    file: Mapped[str | None] = mapped_column(String(200), nullable=True)
    line_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    line_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict] = mapped_column(Json, default=dict)
    collected_by_execution: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assessment.agent_executions.id"), nullable=True)
    created_at: Mapped[datetime] = ts()


class Finding(Base):
    __tablename__ = "findings"
    __table_args__ = {"schema": "assessment"}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.runs.id"), index=True)
    created_by_execution: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assessment.agent_executions.id"), nullable=True)
    dimension: Mapped[str] = mapped_column(String(40))
    criterion_id: Mapped[str] = mapped_column(String(60))
    severity: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(200))
    claim: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text, default="")
    file: Mapped[str] = mapped_column(String(200))
    line: Mapped[int] = mapped_column(Integer)
    # open | confirmed | rejected | unresolved | needs_human_review
    status: Mapped[str] = mapped_column(String(30), default="open")
    needs_human_review: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = ts()


class FindingEvidence(Base):
    __tablename__ = "finding_evidence"
    __table_args__ = {"schema": "assessment"}

    finding_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.findings.id"), primary_key=True)
    evidence_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.evidence.id"), primary_key=True)
    relation: Mapped[str] = mapped_column(String(20), default="supports")


class Review(Base):
    """Append-only. A verdict never overwrites the finding it is about (AGENT-16)."""

    __tablename__ = "reviews"
    __table_args__ = {"schema": "assessment"}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.runs.id"), index=True)
    finding_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.findings.id"))
    execution_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assessment.agent_executions.id"), nullable=True)
    round: Mapped[int] = mapped_column(Integer)
    verdict: Mapped[str] = mapped_column(String(30))
    reason: Mapped[str] = mapped_column(Text)
    evidence_ids: Mapped[list] = mapped_column(Json, default=list)
    created_at: Mapped[datetime] = ts()


class VerificationRequest(Base):
    __tablename__ = "verification_requests"
    __table_args__ = {"schema": "assessment"}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.runs.id"), index=True)
    finding_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.findings.id"))
    requested_by: Mapped[str] = mapped_column(String(20))  # reviewer | advisor
    round: Mapped[int] = mapped_column(Integer)
    probe: Mapped[str] = mapped_column(String(60))
    why: Mapped[str] = mapped_column(Text, default="")
    test_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    test_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="requested")
    result_evidence_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assessment.evidence.id"), nullable=True)
    created_at: Mapped[datetime] = ts()
    completed_at: Mapped[datetime | None] = ts(nullable=True)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("event_id"), {"schema": "assessment"})

    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessment.runs.id"), primary_key=True)
    sequence: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(40))
    agent_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    timestamp: Mapped[datetime] = ts()
    payload: Mapped[dict] = mapped_column(Json, default=dict)
