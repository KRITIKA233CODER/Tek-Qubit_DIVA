"""Job, JobDependency, Part, JobPart, and CustomerPromise schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from backend.schemas.workshop import ISTModel


class PartCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=48)
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=64)
    unit_price_inr: Decimal = Field(ge=0)
    quantity_on_hand: int = Field(default=0, ge=0)
    reserved_quantity: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=2, ge=0)
    supplier_lead_time_hours: int = Field(default=4, ge=0)
    expected_arrival_at: datetime | None = None
    planned_state: str = "in_stock"
    reported_state: str = "in_stock"
    verified_state: str = "verified_in_stock"


class PartUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    unit_price_inr: Decimal | None = Field(default=None, ge=0)
    quantity_on_hand: int | None = Field(default=None, ge=0)
    reserved_quantity: int | None = Field(default=None, ge=0)
    reorder_level: int | None = Field(default=None, ge=0)
    supplier_lead_time_hours: int | None = Field(default=None, ge=0)
    expected_arrival_at: datetime | None = None
    planned_state: str | None = None
    reported_state: str | None = None
    verified_state: str | None = None


class PartRead(ISTModel):
    id: str
    workshop_id: str
    sku: str
    name: str
    category: str
    unit_price_inr: Decimal
    quantity_on_hand: int
    reserved_quantity: int
    reorder_level: int
    supplier_lead_time_hours: int
    expected_arrival_at: datetime | None
    planned_state: str
    reported_state: str
    verified_state: str
    created_at: datetime
    updated_at: datetime


class JobPartCreate(BaseModel):
    part_id: str
    quantity_required: int = Field(default=1, ge=1)


class JobPartRead(ISTModel):
    id: str
    job_id: str
    part_id: str
    quantity_required: int
    planned_state: str
    reported_state: str
    verified_state: str
    created_at: datetime
    updated_at: datetime


class JobDependencyRead(ISTModel):
    id: str
    workshop_id: str
    predecessor_job_id: str
    successor_job_id: str
    dependency_type: str
    min_gap_min: int
    is_hard: bool
    created_at: datetime
    updated_at: datetime


class CustomerPromiseCreate(BaseModel):
    customer_id: str
    promised_at: datetime
    grace_window_min: int = Field(default=15, ge=0)
    sla_penalty_inr: Decimal = Field(default=Decimal("0.00"), ge=0)


class CustomerPromiseRead(ISTModel):
    id: str
    workshop_id: str
    job_id: str
    customer_id: str
    promised_at: datetime
    grace_window_min: int
    sla_penalty_inr: Decimal
    last_notified_at: datetime | None
    planned_state: str
    reported_state: str
    verified_state: str
    created_at: datetime
    updated_at: datetime


class JobCreate(BaseModel):
    vehicle_id: str
    job_code: str = Field(min_length=2, max_length=32)
    title: str = Field(min_length=2, max_length=160)
    description: str = ""
    job_type: str = Field(min_length=2, max_length=48)
    required_skill_code: str = Field(min_length=2, max_length=64)
    min_skill_level: int = Field(default=2, ge=1, le=5)
    required_bay_type: str = Field(min_length=2, max_length=48)
    estimated_duration_min: int = Field(gt=0)
    priority: str = Field(default="normal", pattern="^(critical|high|normal|low)$")
    priority_weight: int = Field(default=10, ge=1)
    estimated_cost_inr: Decimal = Field(ge=0)
    is_walk_in: bool = False
    earliest_start_at: datetime | None = None
    planned_state: str = "unscheduled"
    reported_state: str = "not_started"
    verified_state: str = "unverified"
    parts: list[JobPartCreate] = Field(default_factory=list)
    predecessor_job_ids: list[str] = Field(default_factory=list)
    customer_promise: CustomerPromiseCreate | None = None


class JobUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    estimated_duration_min: int | None = Field(default=None, gt=0)
    priority: str | None = Field(default=None, pattern="^(critical|high|normal|low)$")
    priority_weight: int | None = Field(default=None, ge=1)
    estimated_cost_inr: Decimal | None = Field(default=None, ge=0)
    earliest_start_at: datetime | None = None
    planned_state: str | None = None
    reported_state: str | None = None
    verified_state: str | None = None


class JobRead(ISTModel):
    id: str
    workshop_id: str
    vehicle_id: str
    job_code: str
    title: str
    description: str
    job_type: str
    required_skill_code: str
    min_skill_level: int
    required_bay_type: str
    estimated_duration_min: int
    priority: str
    priority_weight: int
    estimated_cost_inr: Decimal
    is_walk_in: bool
    earliest_start_at: datetime | None
    planned_state: str
    reported_state: str
    verified_state: str
    job_parts: list[JobPartRead] = Field(default_factory=list)
    customer_promise: CustomerPromiseRead | None = None
    created_at: datetime
    updated_at: datetime
