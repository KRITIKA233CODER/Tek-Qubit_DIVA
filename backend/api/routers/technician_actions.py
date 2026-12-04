"""Technician mobile app action and timetable endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.api.deps import get_active_workshop, write_audit_log
from backend.realtime import broadcast_event_sync
from backend.schemas.events import DisruptionEventType
from database.models import (
    Assignment,
    Bay,
    Customer,
    CustomerPromise,
    DisruptionEvent,
    Job,
    JobPart,
    Part,
    ScheduleVersion,
    Technician,
    Vehicle,
    Workshop,
)
from database.session import get_db

IST = ZoneInfo("Asia/Kolkata")

router = APIRouter(prefix="/api/v1/technicians", tags=["technician-actions"])


class TimetableItem(BaseModel):
    assignment_id: str
    job_id: str
    job_code: str
    title: str
    description: str
    job_type: str
    priority: str
    required_skill_code: str
    min_skill_level: int
    bay_id: str
    bay_name: str
    bay_type: str
    vehicle_registration: str
    vehicle_make_model: str
    planned_start_at: datetime
    planned_end_at: datetime
    actual_start_at: datetime | None = None
    actual_end_at: datetime | None = None
    duration_min: int
    status: str  # upcoming, ready, in_progress, paused, waiting_for_part, completed
    planned_state: str
    reported_state: str
    parts_required: list[dict[str, Any]]
    work_instructions: str
    customer_promised_at: datetime | None = None


class TimetableResponse(BaseModel):
    technician_id: str
    technician_name: str
    employee_code: str
    shift_start: str
    shift_end: str
    active_schedule_version: int
    items: list[TimetableItem]


class JobActionRequest(BaseModel):
    notes: str = ""
    pause_reason: str = ""


class PartRequestPayload(BaseModel):
    part_id: str
    quantity: int = 1
    urgency: Literal["low", "normal", "high", "critical"] = "high"
    notes: str = ""


class IssueReportPayload(BaseModel):
    issue_type: Literal[
        "part_missing",
        "part_delayed",
        "job_overrun",
        "bay_issue",
        "equipment_failure",
        "vehicle_defect",
    ]
    job_id: str | None = None
    description: str
    estimated_delay_min: int = 30
    bay_id: str | None = None


@router.get("/{technician_id}/timetable", response_model=TimetableResponse)
def get_technician_timetable(
    technician_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> TimetableResponse:
    """Return the shift timetable and assignments for the technician in the active schedule."""
    tech = db.scalar(
        select(Technician).where(
            Technician.id == technician_id, Technician.workshop_id == workshop.id
        )
    )
    if not tech:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Technician not found.")

    # Find active schedule version
    active_version = db.scalar(
        select(ScheduleVersion).where(
            ScheduleVersion.workshop_id == workshop.id,
            ScheduleVersion.is_active.is_(True),
        )
    )
    if not active_version:
        # Fallback to highest version
        active_version = db.scalar(
            select(ScheduleVersion)
            .where(ScheduleVersion.workshop_id == workshop.id)
            .order_by(ScheduleVersion.version_number.desc())
        )

    if not active_version:
        return TimetableResponse(
            technician_id=tech.id,
            technician_name=tech.full_name,
            employee_code=tech.employee_code,
            shift_start=tech.shift_start.isoformat(),
            shift_end=tech.shift_end.isoformat(),
            active_schedule_version=0,
            items=[],
        )

    assignments = db.scalars(
        select(Assignment)
        .where(
            Assignment.schedule_version_id == active_version.id,
            Assignment.technician_id == tech.id,
        )
        .options(
            selectinload(Assignment.job).selectinload(Job.vehicle),
            selectinload(Assignment.job).selectinload(Job.customer_promise),
            selectinload(Assignment.job)
            .selectinload(Job.job_parts)
            .selectinload(JobPart.part),
        )
        .order_by(Assignment.planned_start_at.asc())
    ).all()

    # Pre-fetch bays
    bay_map = {b.id: b for b in db.scalars(select(Bay).where(Bay.workshop_id == workshop.id))}

    items: list[TimetableItem] = []
    now = datetime.now(IST)

    for assign in assignments:
        job = assign.job
        bay = bay_map.get(assign.bay_id)
        bay_name = bay.name if bay else "Bay"
        bay_type = bay.bay_type if bay else "general_service"

        # Determine user-friendly status
        if assign.reported_state == "completed" or job.reported_state == "completed":
            status_label = "completed"
        elif assign.reported_state == "in_progress" or job.reported_state == "in_progress":
            status_label = "in_progress"
        elif assign.reported_state == "paused" or job.reported_state == "paused":
            status_label = "paused"
        elif any(jp.part.quantity_on_hand < jp.quantity_required for jp in job.job_parts):
            status_label = "waiting_for_part"
        elif assign.planned_start_at <= now <= assign.planned_end_at:
            status_label = "ready"
        else:
            status_label = "upcoming"

        parts_info = [
            {
                "part_id": jp.part_id,
                "sku": jp.part.sku,
                "name": jp.part.name,
                "qty": jp.quantity_required,
                "in_stock": jp.part.quantity_on_hand >= jp.quantity_required,
                "quantity_on_hand": jp.part.quantity_on_hand,
            }
            for jp in job.job_parts
        ]

        duration = int((assign.planned_end_at - assign.planned_start_at).total_seconds() / 60)
        promised_at = job.customer_promise.promised_at if job.customer_promise else None

        items.append(
            TimetableItem(
                assignment_id=assign.id,
                job_id=job.id,
                job_code=job.job_code,
                title=job.title,
                description=job.description,
                job_type=job.job_type,
                priority=job.priority,
                required_skill_code=job.required_skill_code,
                min_skill_level=job.min_skill_level,
                bay_id=assign.bay_id,
                bay_name=bay_name,
                bay_type=bay_type,
                vehicle_registration=job.vehicle.registration_number if job.vehicle else "KA-XX-XXXX",
                vehicle_make_model=f"{job.vehicle.make} {job.vehicle.model}" if job.vehicle else "Car",
                planned_start_at=assign.planned_start_at,
                planned_end_at=assign.planned_end_at,
                actual_start_at=assign.actual_start_at,
                actual_end_at=assign.actual_end_at,
                duration_min=duration,
                status=status_label,
                planned_state=assign.planned_state,
                reported_state=assign.reported_state,
                parts_required=parts_info,
                work_instructions=f"Perform {job.title}. Adhere to safety guidelines. Verify {job.required_skill_code} level {job.min_skill_level} procedures.",
                customer_promised_at=promised_at,
            )
        )

    return TimetableResponse(
        technician_id=tech.id,
        technician_name=tech.full_name,
        employee_code=tech.employee_code,
        shift_start=tech.shift_start.isoformat(),
        shift_end=tech.shift_end.isoformat(),
        active_schedule_version=active_version.version_number,
        items=items,
    )


@router.post("/{technician_id}/jobs/{job_id}/start")
def start_job(
    technician_id: str,
    job_id: str,
    payload: JobActionRequest,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Technician marks a job as started."""
    job = db.scalar(
        select(Job).where(Job.id == job_id, Job.workshop_id == workshop.id)
    )
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    active_version = db.scalar(
        select(ScheduleVersion).where(
            ScheduleVersion.workshop_id == workshop.id,
            ScheduleVersion.is_active.is_(True),
        )
    )
    assignment = None
    if active_version:
        assignment = db.scalar(
            select(Assignment).where(
                Assignment.schedule_version_id == active_version.id,
                Assignment.job_id == job.id,
            )
        )

    now = datetime.now(IST)
    job.reported_state = "in_progress"
    job.planned_state = "in_progress"

    if assignment:
        assignment.reported_state = "in_progress"
        assignment.actual_start_at = now

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="technician",
        actor_id=technician_id,
        action="job.started",
        entity_type="job",
        entity_id=job.id,
        after_state={"reported_state": "in_progress", "started_at": now.isoformat()},
    )
    db.commit()

    # Broadcast real-time update
    broadcast_event_sync(
        "job.started",
        {
            "job_id": job.id,
            "job_code": job.job_code,
            "technician_id": technician_id,
            "started_at": now.isoformat(),
        },
    )
    broadcast_event_sync("schedule.updated", {"reason": f"Job {job.job_code} started"})

    return {"status": "ok", "message": f"Job {job.job_code} started successfully."}


@router.post("/{technician_id}/jobs/{job_id}/pause")
def pause_job(
    technician_id: str,
    job_id: str,
    payload: JobActionRequest,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Technician pauses an in-progress job with a reason."""
    job = db.scalar(select(Job).where(Job.id == job_id, Job.workshop_id == workshop.id))
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    job.reported_state = "paused"
    active_version = db.scalar(
        select(ScheduleVersion).where(
            ScheduleVersion.workshop_id == workshop.id,
            ScheduleVersion.is_active.is_(True),
        )
    )
    if active_version:
        assignment = db.scalar(
            select(Assignment).where(
                Assignment.schedule_version_id == active_version.id,
                Assignment.job_id == job.id,
            )
        )
        if assignment:
            assignment.reported_state = "paused"

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="technician",
        actor_id=technician_id,
        action="job.paused",
        entity_type="job",
        entity_id=job.id,
        after_state={"reported_state": "paused", "reason": payload.pause_reason, "notes": payload.notes},
    )
    db.commit()

    broadcast_event_sync(
        "job.paused",
        {
            "job_id": job.id,
            "job_code": job.job_code,
            "technician_id": technician_id,
            "reason": payload.pause_reason,
            "notes": payload.notes,
        },
    )
    broadcast_event_sync("schedule.updated", {"reason": f"Job {job.job_code} paused"})

    return {"status": "ok", "message": f"Job {job.job_code} paused."}


@router.post("/{technician_id}/jobs/{job_id}/resume")
def resume_job(
    technician_id: str,
    job_id: str,
    payload: JobActionRequest,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Technician resumes a paused job."""
    job = db.scalar(select(Job).where(Job.id == job_id, Job.workshop_id == workshop.id))
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    job.reported_state = "in_progress"
    active_version = db.scalar(
        select(ScheduleVersion).where(
            ScheduleVersion.workshop_id == workshop.id,
            ScheduleVersion.is_active.is_(True),
        )
    )
    if active_version:
        assignment = db.scalar(
            select(Assignment).where(
                Assignment.schedule_version_id == active_version.id,
                Assignment.job_id == job.id,
            )
        )
        if assignment:
            assignment.reported_state = "in_progress"

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="technician",
        actor_id=technician_id,
        action="job.resumed",
        entity_type="job",
        entity_id=job.id,
        after_state={"reported_state": "in_progress"},
    )
    db.commit()

    broadcast_event_sync(
        "job.started",
        {
            "job_id": job.id,
            "job_code": job.job_code,
            "technician_id": technician_id,
            "resumed": True,
        },
    )
    broadcast_event_sync("schedule.updated", {"reason": f"Job {job.job_code} resumed"})

    return {"status": "ok", "message": f"Job {job.job_code} resumed."}


@router.post("/{technician_id}/jobs/{job_id}/complete")
def complete_job(
    technician_id: str,
    job_id: str,
    payload: JobActionRequest,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Technician marks a job completed."""
    job = db.scalar(select(Job).where(Job.id == job_id, Job.workshop_id == workshop.id))
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    now = datetime.now(IST)
    job.reported_state = "completed"
    job.planned_state = "completed"

    active_version = db.scalar(
        select(ScheduleVersion).where(
            ScheduleVersion.workshop_id == workshop.id,
            ScheduleVersion.is_active.is_(True),
        )
    )
    if active_version:
        assignment = db.scalar(
            select(Assignment).where(
                Assignment.schedule_version_id == active_version.id,
                Assignment.job_id == job.id,
            )
        )
        if assignment:
            assignment.reported_state = "completed"
            assignment.actual_end_at = now

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="technician",
        actor_id=technician_id,
        action="job.completed",
        entity_type="job",
        entity_id=job.id,
        after_state={"reported_state": "completed", "completed_at": now.isoformat()},
    )
    db.commit()

    broadcast_event_sync(
        "job.completed",
        {
            "job_id": job.id,
            "job_code": job.job_code,
            "technician_id": technician_id,
            "completed_at": now.isoformat(),
        },
    )
    broadcast_event_sync("schedule.updated", {"reason": f"Job {job.job_code} marked completed"})

    return {"status": "ok", "message": f"Job {job.job_code} completed."}


@router.post("/{technician_id}/jobs/{job_id}/request-part")
def request_part(
    technician_id: str,
    job_id: str,
    payload: PartRequestPayload,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Technician submits a request for a required or missing part."""
    part = db.scalar(
        select(Part).where(Part.id == payload.part_id, Part.workshop_id == workshop.id)
    )
    if not part:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Part not found.")

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="technician",
        actor_id=technician_id,
        action="part.requested",
        entity_type="part",
        entity_id=part.id,
        after_state={
            "job_id": job_id,
            "quantity": payload.quantity,
            "urgency": payload.urgency,
            "notes": payload.notes,
        },
    )
    db.commit()

    broadcast_event_sync(
        "part.status_changed",
        {
            "part_id": part.id,
            "sku": part.sku,
            "job_id": job_id,
            "technician_id": technician_id,
            "urgency": payload.urgency,
        },
    )

    return {"status": "ok", "message": f"Part {part.sku} requested with urgency {payload.urgency}."}


@router.post("/{technician_id}/report-issue")
def report_issue(
    technician_id: str,
    payload: IssueReportPayload,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Technician reports an issue, creating a disruption event and triggering notification."""
    tech = db.scalar(
        select(Technician).where(
            Technician.id == technician_id, Technician.workshop_id == workshop.id
        )
    )
    tech_name = tech.full_name if tech else f"Technician {technician_id}"

    now = datetime.now(IST)

    # Map issue type to EventType
    event_type_map = {
        "part_missing": "PART_DELAY",
        "part_delayed": "PART_DELAY",
        "job_overrun": "JOB_OVERRUN",
        "bay_issue": "BAY_ISSUE",
        "equipment_failure": "BAY_ISSUE",
        "vehicle_defect": "JOB_OVERRUN",
    }
    event_type = event_type_map.get(payload.issue_type, "JOB_OVERRUN")

    event = DisruptionEvent(
        workshop_id=workshop.id,
        event_type=event_type,
        source_channel="technician_app",
        raw_text=f"[{payload.issue_type}] Reported by {tech_name}: {payload.description}",
        raw_payload={"description": payload.description, "issue_type": payload.issue_type},
        extracted_payload={
            "technician_id": technician_id,
            "job_id": payload.job_id,
            "bay_id": payload.bay_id,
            "estimated_delay_min": payload.estimated_delay_min,
            "issue_type": payload.issue_type,
        },
        normalized_payload={"technician_id": technician_id, "job_id": payload.job_id},
        validation_result={"status": "ACCEPTED"},
        validation_status="ACCEPTED",
        extraction_confidence=1.0,
        idempotency_key=f"tech_issue_{technician_id}_{int(now.timestamp())}",
    )
    db.add(event)
    db.flush()
    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="technician",
        actor_id=technician_id,
        action="technician.issue_reported",
        entity_type="disruption_event",
        entity_id=event.id,
        after_state=payload.model_dump(),
    )
    db.commit()

    broadcast_event_sync(
        "technician.issue_reported",
        {
            "event_id": event.id,
            "technician_id": technician_id,
            "technician_name": tech_name,
            "issue_type": payload.issue_type,
            "description": payload.description,
            "delay_minutes": payload.estimated_delay_min,
        },
    )
    broadcast_event_sync(
        "disruption.created",
        {
            "event_id": event.id,
            "event_type": event_type,
            "source": "technician_app",
            "message": payload.description,
        },
    )

    return {
        "status": "ok",
        "event_id": event.id,
        "message": "Issue submitted and sent to workshop recovery engine.",
    }
