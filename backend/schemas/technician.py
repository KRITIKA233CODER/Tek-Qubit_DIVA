"""Technician and skill matrix schemas."""

from __future__ import annotations

from datetime import datetime, time
from decimal import Decimal

from pydantic import BaseModel, Field

from backend.schemas.workshop import ISTModel


class TechnicianSkillUpsert(BaseModel):
    skill_code: str = Field(min_length=2, max_length=64)
    skill_name: str = Field(min_length=2, max_length=120)
    skill_category: str = Field(pattern="^(core|specialist)$")
    proficiency_level: int = Field(default=3, ge=1, le=5)
    is_certified: bool = True


class TechnicianSkillRead(ISTModel):
    id: str
    technician_id: str
    skill_code: str
    skill_name: str
    skill_category: str
    proficiency_level: int
    is_certified: bool
    created_at: datetime
    updated_at: datetime


class TechnicianCreate(BaseModel):
    employee_code: str = Field(min_length=2, max_length=32)
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=5, max_length=24)
    shift_start: time
    shift_end: time
    hourly_rate_inr: Decimal = Field(ge=0)
    is_active: bool = True
    planned_state: str = "on_shift"
    reported_state: str = "present"
    verified_state: str = "verified_on_floor"
    skills: list[TechnicianSkillUpsert] = Field(default_factory=list)


class TechnicianUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    shift_start: time | None = None
    shift_end: time | None = None
    hourly_rate_inr: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None
    planned_state: str | None = None
    reported_state: str | None = None
    verified_state: str | None = None


class TechnicianRead(ISTModel):
    id: str
    workshop_id: str
    employee_code: str
    full_name: str
    phone: str
    shift_start: time
    shift_end: time
    hourly_rate_inr: Decimal
    is_active: bool
    planned_state: str
    reported_state: str
    verified_state: str
    skills: list[TechnicianSkillRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
