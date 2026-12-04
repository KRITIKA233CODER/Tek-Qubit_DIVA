"""Job, JobDependency, Part, JobPart, and CustomerPromise ORM models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TZDateTime, TimestampMixin, id_pk_column

if TYPE_CHECKING:
    from database.models.customer import Customer, Vehicle
    from database.models.schedule import Assignment
    from database.models.workshop import Workshop


class Part(TimestampMixin, Base):
    """Spare part SKU with INR unit pricing and operational stock states."""

    __tablename__ = "parts"
    __table_args__ = (
        UniqueConstraint("workshop_id", "sku", name="uq_parts_workshop_sku"),
        CheckConstraint("quantity_on_hand >= 0", name="ck_parts_qty_non_negative"),
        CheckConstraint("reserved_quantity >= 0", name="ck_parts_reserved_non_negative"),
        CheckConstraint("unit_price_inr >= 0", name="ck_parts_price_non_negative"),
        Index("ix_parts_workshop_category", "workshop_id", "category"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    sku: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    unit_price_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    quantity_on_hand: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reorder_level: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    supplier_lead_time_hours: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    expected_arrival_at: Mapped[datetime | None] = mapped_column(
        TZDateTime(), nullable=True
    )

    planned_state: Mapped[str] = mapped_column(String(32), default="in_stock", nullable=False)
    reported_state: Mapped[str] = mapped_column(String(32), default="in_stock", nullable=False)
    verified_state: Mapped[str] = mapped_column(
        String(32), default="verified_in_stock", nullable=False
    )

    workshop: Mapped[Workshop] = relationship(back_populates="parts")
    job_parts: Mapped[list[JobPart]] = relationship(back_populates="part")


class Job(TimestampMixin, Base):
    """Vehicle service job with skill, bay compatibility, duration, and operational states."""

    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("workshop_id", "job_code", name="uq_jobs_workshop_code"),
        CheckConstraint("estimated_duration_min > 0", name="ck_jobs_duration_positive"),
        CheckConstraint("min_skill_level >= 1 AND min_skill_level <= 5", name="ck_jobs_skill_lvl"),
        CheckConstraint(
            "priority IN ('critical', 'high', 'normal', 'low')", name="ck_jobs_priority_valid"
        ),
        CheckConstraint("estimated_cost_inr >= 0", name="ck_jobs_cost_non_negative"),
        Index("ix_jobs_workshop_priority", "workshop_id", "priority"),
        Index("ix_jobs_workshop_skill", "workshop_id", "required_skill_code"),
        Index("ix_jobs_vehicle", "vehicle_id"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    job_code: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    job_type: Mapped[str] = mapped_column(String(48), nullable=False)
    required_skill_code: Mapped[str] = mapped_column(String(64), nullable=False)
    min_skill_level: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    required_bay_type: Mapped[str] = mapped_column(String(48), nullable=False)
    estimated_duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default="normal", nullable=False)
    priority_weight: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    estimated_cost_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_walk_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    earliest_start_at: Mapped[datetime | None] = mapped_column(
        TZDateTime(), nullable=True
    )

    planned_state: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False)
    reported_state: Mapped[str] = mapped_column(String(32), default="not_started", nullable=False)
    verified_state: Mapped[str] = mapped_column(String(32), default="unverified", nullable=False)

    workshop: Mapped[Workshop] = relationship(back_populates="jobs")
    vehicle: Mapped[Vehicle] = relationship(back_populates="jobs")
    job_parts: Mapped[list[JobPart]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    customer_promise: Mapped[CustomerPromise | None] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    assignments: Mapped[list[Assignment]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    predecessor_links: Mapped[list[JobDependency]] = relationship(
        foreign_keys="JobDependency.successor_job_id",
        back_populates="successor_job",
        cascade="all, delete-orphan",
    )
    successor_links: Mapped[list[JobDependency]] = relationship(
        foreign_keys="JobDependency.predecessor_job_id",
        back_populates="predecessor_job",
        cascade="all, delete-orphan",
    )


class JobDependency(TimestampMixin, Base):
    """Directed precedence dependency between two jobs (predecessor -> successor)."""

    __tablename__ = "job_dependencies"
    __table_args__ = (
        UniqueConstraint("predecessor_job_id", "successor_job_id", name="uq_job_dep_pair"),
        CheckConstraint(
            "predecessor_job_id != successor_job_id", name="ck_job_dep_no_self_loop"
        ),
        CheckConstraint("min_gap_min >= 0", name="ck_job_dep_gap_non_negative"),
        Index("ix_job_deps_predecessor", "predecessor_job_id"),
        Index("ix_job_deps_successor", "successor_job_id"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    predecessor_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    successor_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(
        String(32), default="finish_to_start", nullable=False
    )
    min_gap_min: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_hard: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    workshop: Mapped[Workshop] = relationship(back_populates="job_dependencies")
    predecessor_job: Mapped[Job] = relationship(
        foreign_keys=[predecessor_job_id], back_populates="successor_links"
    )
    successor_job: Mapped[Job] = relationship(
        foreign_keys=[successor_job_id], back_populates="predecessor_links"
    )


class JobPart(TimestampMixin, Base):
    """Required spare parts bill of materials for a job."""

    __tablename__ = "job_parts"
    __table_args__ = (
        UniqueConstraint("job_id", "part_id", name="uq_job_parts_job_part"),
        CheckConstraint("quantity_required > 0", name="ck_job_parts_qty_positive"),
        Index("ix_job_parts_part", "part_id"),
    )

    id: Mapped[str] = id_pk_column()
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    part_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("parts.id", ondelete="RESTRICT"), nullable=False
    )
    quantity_required: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    planned_state: Mapped[str] = mapped_column(String(32), default="allocated", nullable=False)
    reported_state: Mapped[str] = mapped_column(String(32), default="allocated", nullable=False)
    verified_state: Mapped[str] = mapped_column(
        String(32), default="verified_available", nullable=False
    )

    job: Mapped[Job] = relationship(back_populates="job_parts")
    part: Mapped[Part] = relationship(back_populates="job_parts")


class CustomerPromise(TimestampMixin, Base):
    """Committed customer delivery timestamp and SLA exposure in INR."""

    __tablename__ = "customer_promises"
    __table_args__ = (
        UniqueConstraint("job_id", name="uq_customer_promises_job"),
        CheckConstraint("grace_window_min >= 0", name="ck_customer_promises_grace"),
        CheckConstraint("sla_penalty_inr >= 0", name="ck_customer_promises_penalty"),
        Index("ix_customer_promises_workshop_promised", "workshop_id", "promised_at"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    promised_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False)
    grace_window_min: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    sla_penalty_inr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    last_notified_at: Mapped[datetime | None] = mapped_column(
        TZDateTime(), nullable=True
    )

    planned_state: Mapped[str] = mapped_column(String(32), default="on_track", nullable=False)
    reported_state: Mapped[str] = mapped_column(String(32), default="communicated", nullable=False)
    verified_state: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)

    workshop: Mapped[Workshop] = relationship(back_populates="customer_promises")
    job: Mapped[Job] = relationship(back_populates="customer_promise")
    customer: Mapped[Customer] = relationship(back_populates="customer_promises")
