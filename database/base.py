"""SQLAlchemy declarative base, timestamp mixins, and deterministic ID utilities."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import DateTime, Dialect, String, TypeDecorator, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class TZDateTime(TypeDecorator[datetime]):
    """Timezone-aware DateTime stored consistently in UTC across PostgreSQL and SQLite."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        utc_val = value.astimezone(timezone.utc)
        if dialect.name == "sqlite":
            return utc_val.replace(tzinfo=None)
        return utc_val

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


NAMESPACE_GARAGEOS = uuid.UUID("7f3c9d1a-4b28-4e6c-9f2a-1d5e8a3b4c10")


def deterministic_id(key: str) -> str:
    """Generate a repeatable UUIDv5 string from a stable domain key."""
    return str(uuid.uuid5(NAMESPACE_GARAGEOS, key))


def new_id() -> str:
    """Generate a random UUID4 string for runtime-created records."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def to_ist(dt: datetime | None, tz_name: str = "Asia/Kolkata") -> datetime | None:
    """Normalize a datetime to Asia/Kolkata timezone (treating naive SQLite values as UTC)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ZoneInfo(tz_name))


class Base(DeclarativeBase):
    """Base declarative class for all GARAGEOS ORM models."""


class TimestampMixin:
    """Standard UTC timezone-aware audit timestamps for every table."""

    created_at: Mapped[datetime] = mapped_column(
        TZDateTime(),
        default=utc_now,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime(),
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
        nullable=False,
    )


def id_pk_column() -> Mapped[str]:
    """Return a standard 36-char UUID string primary key column."""
    return mapped_column(String(36), primary_key=True, default=new_id)
