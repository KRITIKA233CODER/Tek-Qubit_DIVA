"""Customer and Vehicle ORM models."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin, id_pk_column

if TYPE_CHECKING:
    from database.models.job import CustomerPromise, Job
    from database.models.workshop import Workshop


class Customer(TimestampMixin, Base):
    """Workshop customer with preferred India-first language and communication opt-in."""

    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("workshop_id", "customer_code", name="uq_customers_workshop_code"),
        CheckConstraint("preferred_language IN ('en', 'hi')", name="ck_customers_lang_valid"),
        CheckConstraint("tier IN ('standard', 'priority', 'fleet')", name="ck_customers_tier_valid"),
        Index("ix_customers_workshop_phone", "workshop_id", "phone"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    customer_code: Mapped[str] = mapped_column(String(32), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(24), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    tier: Mapped[str] = mapped_column(String(24), default="standard", nullable=False)

    workshop: Mapped[Workshop] = relationship(back_populates="customers")
    vehicles: Mapped[list[Vehicle]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    customer_promises: Mapped[list[CustomerPromise]] = relationship(back_populates="customer")


class Vehicle(TimestampMixin, Base):
    """Customer vehicle identified by Indian RTO registration number."""

    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint("workshop_id", "registration_number", name="uq_vehicles_workshop_reg"),
        CheckConstraint("odometer_km >= 0", name="ck_vehicles_odometer_non_negative"),
        Index("ix_vehicles_customer", "customer_id"),
    )

    id: Mapped[str] = id_pk_column()
    workshop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    registration_number: Mapped[str] = mapped_column(String(32), nullable=False)
    make: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    fuel_type: Mapped[str] = mapped_column(String(24), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    odometer_km: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    workshop: Mapped[Workshop] = relationship(back_populates="vehicles")
    customer: Mapped[Customer] = relationship(back_populates="vehicles")
    jobs: Mapped[list[Job]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
