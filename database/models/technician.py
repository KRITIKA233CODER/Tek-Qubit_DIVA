"""Technician and TechnicianSkill ORM models."""

from __future__ import annotations

from datetime import time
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
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin, id_pk_column

if TYPE_CHECKING:
    from database.models.schedule import Assignment
    from database.models.workshop import Workshop


class Technician(TimestampMixin, Base):
    """Workshop technician with shift window, INR labor rate, and operational truth states."""

    __tablename__ = "technicians"
    __table_args__ = (
        UniqueConstraint("workshop_id", "employee_code", name="uq_technicians_workshop_emp_code"),
        CheckConstraint("shift_end > shift_start", name="ck_technicians_shift_valid"),
        CheckConstraint("hourly_rate_inr >= 0", name="ck_technicians_rate_non_negative"),
        Index("ix_technicians_workshop_active", "workshop_id", "is_active"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    employee_code: Mapped[str] = mapped_column(String(32), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(24), nullable=False)
    shift_start: Mapped[time] = mapped_column(Time(), nullable=False)
    shift_end: Mapped[time] = mapped_column(Time(), nullable=False)
    hourly_rate_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    planned_state: Mapped[str] = mapped_column(String(32), default="on_shift", nullable=False)
    reported_state: Mapped[str] = mapped_column(String(32), default="present", nullable=False)
    verified_state: Mapped[str] = mapped_column(
        String(32), default="verified_on_floor", nullable=False
    )

    workshop: Mapped[Workshop] = relationship(back_populates="technicians")
    skills: Mapped[list[TechnicianSkill]] = relationship(
        back_populates="technician", cascade="all, delete-orphan"
    )
    assignments: Mapped[list[Assignment]] = relationship(back_populates="technician")


class TechnicianSkill(TimestampMixin, Base):
    """Skill matrix mapping technicians to core and specialist skill categories."""

    __tablename__ = "technician_skills"
    __table_args__ = (
        UniqueConstraint("technician_id", "skill_code", name="uq_tech_skills_tech_skill"),
        CheckConstraint("proficiency_level >= 1 AND proficiency_level <= 5", name="ck_tech_skill_lvl"),
        CheckConstraint(
            "skill_category IN ('core', 'specialist')", name="ck_tech_skill_category_valid"
        ),
        Index("ix_tech_skills_code_category", "skill_code", "skill_category"),
    )

    id: Mapped[str] = id_pk_column()
    technician_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("technicians.id", ondelete="CASCADE"), nullable=False
    )
    skill_code: Mapped[str] = mapped_column(String(64), nullable=False)
    skill_name: Mapped[str] = mapped_column(String(120), nullable=False)
    skill_category: Mapped[str] = mapped_column(String(24), nullable=False)
    proficiency_level: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    is_certified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    technician: Mapped[Technician] = relationship(back_populates="skills")
