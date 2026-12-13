import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import mapped_column

SCHEMAS = ("identity", "courses", "progress", "workspace", "submissions", "assessment", "review")


def utcnow() -> datetime:
    return datetime.now(UTC)


def uuid_pk():
    return mapped_column(primary_key=True, default=uuid.uuid4)


def ts(nullable: bool = False, default=utcnow):
    return mapped_column(DateTime(timezone=True), nullable=nullable, default=default if not nullable else None)


Json = JSONB
