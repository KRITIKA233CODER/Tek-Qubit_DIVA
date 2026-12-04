"""ScheduleVersion, Assignment, DisruptionEvent, AuditLog, and Snapshot schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from backend.schemas.job import (
    CustomerPromiseRead,
    JobDependencyRead,
    JobPartRead,
    JobRead,
    PartRead,
)
from backend.schemas.technician import TechnicianRead, TechnicianSkillRead
from backend.schemas.workshop import (
    BayRead,
    CustomerRead,
    ISTModel,
    SnapshotMetricsRead,
    VehicleRead,
    WorkshopRead,
)


class AssignmentCreate(BaseModel):
    schedule_version_id: str
    job_id: str
    bay_id: str
    technician_id: str
    planned_start_at: datetime
    planned_end_at: datetime
    is_locked: bool = False
    planned_state: str = "scheduled"
    reported_state: str = "pending"
    verified_state: str = "unverified"


class AssignmentUpdate(BaseModel):
    bay_id: str | None = None
    technician_id: str | None = None
    planned_start_at: datetime | None = None
    planned_end_at: datetime | None = None
    actual_start_at: datetime | None = None
    actual_end_at: datetime | None = None
    is_locked: bool | None = None
    planned_state: str | None = None
    reported_state: str | None = None
    verified_state: str | None = None


class AssignmentRead(ISTModel):
    id: str
    workshop_id: str
    schedule_version_id: str
    job_id: str
    bay_id: str
    technician_id: str
    planned_start_at: datetime
    planned_end_at: datetime
    actual_start_at: datetime | None
    actual_end_at: datetime | None
    is_locked: bool
    planned_state: str
    reported_state: str
    verified_state: str
    created_at: datetime
    updated_at: datetime


class ScheduleVersionCreate(BaseModel):
    label: str = Field(min_length=2, max_length=160)
    parent_version_id: str | None = None
    status: str = Field(default="draft", pattern="^(draft|proposed|active|superseded|rejected)$")
    solver_status: str = "manual"
    stability_score: float = 100.0
    total_delay_min: int = 0
    created_by: str = "manager"


class ScheduleVersionUpdate(BaseModel):
    label: str | None = None
    status: str | None = Field(default=None, pattern="^(draft|proposed|active|superseded|rejected)$")
    activate: bool | None = None
    expected_active_version_id: str | None = None


class ScheduleVersionRead(ISTModel):
    id: str
    workshop_id: str
    version_number: int
    parent_version_id: str | None
    trigger_event_id: str | None
    label: str
    status: str
    is_active: bool
    solver_status: str
    stability_score: float
    total_delay_min: int
    created_by: str
    created_at: datetime
    updated_at: datetime


class ScheduleVersionDetailRead(ScheduleVersionRead):
    assignments: list[AssignmentRead] = Field(default_factory=list)


class DisruptionEventRead(ISTModel):
    id: str
    workshop_id: str
    idempotency_key: str
    event_type: str
    source_channel: str
    raw_text: str
    raw_payload: dict[str, Any]
    extracted_payload: dict[str, Any]
    normalized_payload: dict[str, Any]
    validation_result: dict[str, Any]
    validation_status: str
    extraction_confidence: float | None
    event_fingerprint: str | None
    status: str
    base_schedule_version_id: str | None
    resulting_schedule_version_id: str | None
    requires_approval: bool
    explanation_summary: str
    error_detail: str | None
    created_at: datetime
    updated_at: datetime


class AuditLogRead(ISTModel):
    id: str
    workshop_id: str
    actor_type: str
    actor_id: str
    action: str
    entity_type: str
    entity_id: str
    schedule_version_id: str | None
    before_state: dict[str, Any] | None
    after_state: dict[str, Any] | None
    metadata_json: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class WorkshopSnapshotRead(ISTModel):
    snapshot_at: datetime
    workshop: WorkshopRead
    active_schedule_version: ScheduleVersionRead | None
    bays: list[BayRead]
    technicians: list[TechnicianRead]
    technician_skills: list[TechnicianSkillRead]
    customers: list[CustomerRead]
    vehicles: list[VehicleRead]
    jobs: list[JobRead]
    job_dependencies: list[JobDependencyRead]
    parts: list[PartRead]
    job_parts: list[JobPartRead]
    customer_promises: list[CustomerPromiseRead]
    assignments: list[AssignmentRead]
    schedule_versions: list[ScheduleVersionRead]
    disruption_events: list[DisruptionEventRead]
    recent_audit_logs: list[AuditLogRead]
    metrics: SnapshotMetricsRead

    # Direct flat operational metric fields for high-performance dashboard consumption
    workshop_id: str | None = None
    workshop_name: str | None = None
    total_bays: int = 0
    occupied_bays: int = 0
    total_technicians: int = 0
    available_technicians: int = 0
    active_jobs: int = 0
    completed_jobs: int = 0
    delayed_jobs: int = 0
    jobs_at_risk: int = 0
    pending_approvals: int = 0
    active_disruptions: int = 0
    schedule_version: int = 1
    last_updated: str | None = None
