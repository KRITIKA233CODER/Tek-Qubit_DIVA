"""ScheduleVersion, Assignment, DisruptionEvent, and AuditLog ORM models."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TZDateTime, TimestampMixin, id_pk_column

if TYPE_CHECKING:
    from database.models.job import Job
    from database.models.technician import Technician
    from database.models.workshop import Bay, Workshop


class ScheduleVersion(TimestampMixin, Base):
    """Immutable versioned schedule container for safe optimistic concurrency and auditability."""

    __tablename__ = "schedule_versions"
    __table_args__ = (
        UniqueConstraint("workshop_id", "version_number", name="uq_sched_ver_workshop_num"),
        CheckConstraint("version_number >= 1", name="ck_sched_ver_num_positive"),
        CheckConstraint(
            "status IN ('draft', 'proposed', 'active', 'superseded', 'rejected')",
            name="ck_sched_ver_status_valid",
        ),
        Index("ix_sched_ver_workshop_active", "workshop_id", "is_active"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("schedule_versions.id", ondelete="SET NULL"), nullable=True
    )
    trigger_event_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey(
            "disruption_events.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_schedule_versions_trigger_event",
        ),
        nullable=True,
    )
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="draft", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    solver_status: Mapped[str] = mapped_column(String(32), default="baseline", nullable=False)
    stability_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    total_delay_min: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), default="system", nullable=False)

    workshop: Mapped[Workshop] = relationship(
        back_populates="schedule_versions", foreign_keys=[workshop_id]
    )
    parent_version: Mapped[ScheduleVersion | None] = relationship(
        remote_side=[id], foreign_keys=[parent_version_id]
    )
    trigger_event: Mapped[DisruptionEvent | None] = relationship(
        foreign_keys=[trigger_event_id], post_update=True
    )
    assignments: Mapped[list[Assignment]] = relationship(
        back_populates="schedule_version", cascade="all, delete-orphan"
    )


class Assignment(TimestampMixin, Base):
    """Bay + Technician + Time window assignment strictly scoped to a ScheduleVersion."""

    __tablename__ = "assignments"
    __table_args__ = (
        UniqueConstraint("schedule_version_id", "job_id", name="uq_assignments_version_job"),
        CheckConstraint("planned_end_at > planned_start_at", name="ck_assignments_window_valid"),
        Index("ix_assignments_ver_bay_start", "schedule_version_id", "bay_id", "planned_start_at"),
        Index(
            "ix_assignments_ver_tech_start",
            "schedule_version_id",
            "technician_id",
            "planned_start_at",
        ),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    schedule_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("schedule_versions.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    bay_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bays.id", ondelete="RESTRICT"), nullable=False
    )
    technician_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("technicians.id", ondelete="RESTRICT"), nullable=False
    )
    planned_start_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False)
    planned_end_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False)
    actual_start_at: Mapped[datetime | None] = mapped_column(
        TZDateTime(), nullable=True
    )
    actual_end_at: Mapped[datetime | None] = mapped_column(TZDateTime(), nullable=True)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    planned_state: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False)
    reported_state: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    verified_state: Mapped[str] = mapped_column(String(32), default="unverified", nullable=False)

    workshop: Mapped[Workshop] = relationship(back_populates="assignments")
    schedule_version: Mapped[ScheduleVersion] = relationship(back_populates="assignments")
    job: Mapped[Job] = relationship(back_populates="assignments")
    bay: Mapped[Bay] = relationship(back_populates="assignments")
    technician: Mapped[Technician] = relationship(back_populates="assignments")


class DisruptionEvent(TimestampMixin, Base):
    """Recorded operational disruption event with idempotency and version linkage."""

    __tablename__ = "disruption_events"
    __table_args__ = (
        UniqueConstraint("workshop_id", "idempotency_key", name="uq_disruption_idempotency"),
        Index("ix_disruption_workshop_status", "workshop_id", "status", "created_at"),
        Index("ix_disruption_workshop_val_status", "workshop_id", "validation_status", "created_at"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    source_channel: Mapped[str] = mapped_column(String(32), default="api", nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    extracted_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    normalized_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    validation_result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    extraction_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    event_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="received", nullable=False)
    base_schedule_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("schedule_versions.id", ondelete="SET NULL"), nullable=True
    )
    resulting_schedule_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("schedule_versions.id", ondelete="SET NULL"), nullable=True
    )
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    explanation_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)

    workshop: Mapped[Workshop] = relationship(back_populates="disruption_events")
    base_schedule_version: Mapped[ScheduleVersion | None] = relationship(
        foreign_keys=[base_schedule_version_id]
    )
    resulting_schedule_version: Mapped[ScheduleVersion | None] = relationship(
        foreign_keys=[resulting_schedule_version_id]
    )


class AuditLog(TimestampMixin, Base):
    """Append-only operational audit record for state changes, commits, and resets."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_workshop_created", "workshop_id", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    schedule_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("schedule_versions.id", ondelete="SET NULL"), nullable=True
    )
    before_state: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    after_state: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    workshop: Mapped[Workshop] = relationship(back_populates="audit_logs")
    schedule_version: Mapped[ScheduleVersion | None] = relationship(
        foreign_keys=[schedule_version_id]
    )
