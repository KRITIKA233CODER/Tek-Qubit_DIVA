"""Workshop, Bay, Customer, Vehicle, and Normalized Snapshot schemas."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from database.base import to_ist


class ISTModel(BaseModel):
    """Base schema that normalizes datetimes to Asia/Kolkata (+05:30)."""

    model_config = ConfigDict(from_attributes=True)

    @field_validator("*", mode="before")
    @classmethod
    def _normalize_datetimes_to_ist(cls, value: Any) -> Any:
        if isinstance(value, datetime):
            return to_ist(value)
        return value


class HealthResponse(BaseModel):
    status: str
    database: str
    timezone: str


class WorkshopRead(ISTModel):
    id: str
    code: str
    name: str
    city: str
    state: str
    timezone: str
    currency: str
    open_time: time
    close_time: time
    operational_date: date
    active_schedule_version_id: str | None
    auto_execute_low_risk: bool
    planned_state: str
    reported_state: str
    verified_state: str
    created_at: datetime
    updated_at: datetime


class WorkshopUpdate(BaseModel):
    name: str | None = None
    open_time: time | None = None
    close_time: time | None = None
    auto_execute_low_risk: bool | None = None
    planned_state: str | None = None
    reported_state: str | None = None
    verified_state: str | None = None


class BayCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    bay_type: str = Field(min_length=2, max_length=48)
    supported_job_types: list[str] = Field(default_factory=list)
    capacity: int = Field(default=1, ge=1)
    is_active: bool = True
    planned_state: str = "available"
    reported_state: str = "idle"
    verified_state: str = "verified_ready"


class BayUpdate(BaseModel):
    name: str | None = None
    bay_type: str | None = None
    supported_job_types: list[str] | None = None
    capacity: int | None = Field(default=None, ge=1)
    is_active: bool | None = None
    planned_state: str | None = None
    reported_state: str | None = None
    verified_state: str | None = None


class BayRead(ISTModel):
    id: str
    workshop_id: str
    code: str
    name: str
    bay_type: str
    supported_job_types: list[str]
    capacity: int
    is_active: bool
    planned_state: str
    reported_state: str
    verified_state: str
    created_at: datetime
    updated_at: datetime


class CustomerRead(ISTModel):
    id: str
    workshop_id: str
    customer_code: str
    full_name: str
    phone: str
    preferred_language: str
    whatsapp_opt_in: bool
    tier: str
    created_at: datetime
    updated_at: datetime


class VehicleRead(ISTModel):
    id: str
    workshop_id: str
    customer_id: str
    registration_number: str
    make: str
    model: str
    fuel_type: str
    year: int
    odometer_km: int
    created_at: datetime
    updated_at: datetime


class SnapshotMetricsRead(BaseModel):
    total_bays: int
    active_bays: int
    total_technicians: int
    active_technicians: int
    specialist_skill_categories: int
    total_jobs: int
    scheduled_jobs: int
    in_progress_jobs: int
    completed_jobs: int
    total_parts: int
    low_stock_parts: int
    promises_at_risk: int
    open_disruptions: int
    total_estimated_revenue_inr: Decimal


class ResetDemoResponse(BaseModel):
    status: str
    workshop_id: str
    active_schedule_version_id: str | None
    counts: dict[str, int]
