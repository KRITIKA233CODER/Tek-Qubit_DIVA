"""Workshop and Bay ORM models."""

from __future__ import annotations

from datetime import date, time
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin, id_pk_column

if TYPE_CHECKING:
    from database.models.customer import Customer, Vehicle
    from database.models.job import CustomerPromise, Job, JobDependency, Part
    from database.models.schedule import (
        Assignment,
        AuditLog,
        DisruptionEvent,
        ScheduleVersion,
    )
    from database.models.technician import Technician


class Workshop(TimestampMixin, Base):
    """Operational configuration and concurrency anchor for an automobile workshop."""

    __tablename__ = "workshops"
    __table_args__ = (
        UniqueConstraint("code", name="uq_workshops_code"),
        CheckConstraint("close_time > open_time", name="ck_workshops_hours_valid"),
    )

    id: Mapped[str] = id_pk_column()
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    state: Mapped[str] = mapped_column(String(80), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    open_time: Mapped[time] = mapped_column(Time(), nullable=False)
    close_time: Mapped[time] = mapped_column(Time(), nullable=False)
    operational_date: Mapped[date] = mapped_column(Date(), nullable=False)
    active_schedule_version_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey(
            "schedule_versions.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_workshops_active_schedule_version",
        ),
        nullable=True,
    )
    auto_execute_low_risk: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    planned_state: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    reported_state: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    verified_state: Mapped[str] = mapped_column(String(32), default="verified_open", nullable=False)

    bays: Mapped[list[Bay]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    technicians: Mapped[list[Technician]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    customers: Mapped[list[Customer]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    vehicles: Mapped[list[Vehicle]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    parts: Mapped[list[Part]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    jobs: Mapped[list[Job]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    job_dependencies: Mapped[list[JobDependency]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    customer_promises: Mapped[list[CustomerPromise]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    schedule_versions: Mapped[list[ScheduleVersion]] = relationship(
        back_populates="workshop",
        foreign_keys="ScheduleVersion.workshop_id",
        cascade="all, delete-orphan",
    )
    active_schedule_version: Mapped[ScheduleVersion | None] = relationship(
        foreign_keys=[active_schedule_version_id],
        post_update=True,
    )
    assignments: Mapped[list[Assignment]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    disruption_events: Mapped[list[DisruptionEvent]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list[AuditLog]] = relationship(
        back_populates="workshop", cascade="all, delete-orphan"
    )


class Bay(TimestampMixin, Base):
    """Physical workshop service bay with strict compatibility capabilities."""

    __tablename__ = "bays"
    __table_args__ = (
        UniqueConstraint("workshop_id", "code", name="uq_bays_workshop_code"),
        CheckConstraint("capacity >= 1", name="ck_bays_capacity_positive"),
        Index("ix_bays_workshop_type", "workshop_id", "bay_type"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    bay_type: Mapped[str] = mapped_column(String(48), nullable=False)
    supported_job_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    planned_state: Mapped[str] = mapped_column(String(32), default="available", nullable=False)
    reported_state: Mapped[str] = mapped_column(String(32), default="idle", nullable=False)
    verified_state: Mapped[str] = mapped_column(String(32), default="verified_ready", nullable=False)

    workshop: Mapped[Workshop] = relationship(back_populates="bays")
    assignments: Mapped[list[Assignment]] = relationship(back_populates="bay")
