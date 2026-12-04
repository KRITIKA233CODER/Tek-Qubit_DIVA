"""Workshop state, normalized digital twin snapshot, customers, vehicles, and audit logs."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.api.deps import apply_partial_update, get_active_workshop, write_audit_log
from backend.orchestration.store import workflow_store
from backend.schemas.schedule import AuditLogRead, WorkshopSnapshotRead
from backend.schemas.workshop import (
    CustomerRead,
    SnapshotMetricsRead,
    VehicleRead,
    WorkshopRead,
    WorkshopUpdate,
)
from database.base import to_ist, utc_now
from database.models import (
    Assignment,
    AuditLog,
    Bay,
    Customer,
    CustomerPromise,
    DisruptionEvent,
    Job,
    JobDependency,
    JobPart,
    Part,
    ScheduleVersion,
    Technician,
    TechnicianSkill,
    Vehicle,
    Workshop,
)
from database.session import get_db

router = APIRouter(prefix="/api/v1", tags=["workshop"])


@router.get("/workshop", response_model=WorkshopRead)
@router.get("/workshops/active", response_model=WorkshopRead)
def read_workshop(workshop: Workshop = Depends(get_active_workshop)) -> Workshop:
    """Return active workshop configuration and state."""
    return workshop


@router.patch("/workshop", response_model=WorkshopRead)
def update_workshop(
    payload: WorkshopUpdate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Workshop:
    """Update workshop configuration or operational states with audit trail."""
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    if updates:
        before, after = apply_partial_update(workshop, updates)
        write_audit_log(
            db,
            workshop_id=workshop.id,
            actor_type="manager",
            actor_id="api",
            action="workshop.updated",
            entity_type="workshop",
            entity_id=workshop.id,
            schedule_version_id=workshop.active_schedule_version_id,
            before_state=before,
            after_state=after,
        )
        db.commit()
        db.refresh(workshop)
    return workshop


@router.get("/workshop/snapshot", response_model=WorkshopSnapshotRead)
def read_workshop_snapshot(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> WorkshopSnapshotRead:
    """Return a single normalized digital twin snapshot read directly from the database."""
    bays = list(
        db.scalars(
            select(Bay).where(Bay.workshop_id == workshop.id).order_by(Bay.code.asc())
        )
    )
    technicians = list(
        db.scalars(
            select(Technician)
            .where(Technician.workshop_id == workshop.id)
            .options(selectinload(Technician.skills))
            .order_by(Technician.employee_code.asc())
        )
    )
    tech_ids = [t.id for t in technicians]
    technician_skills = (
        list(
            db.scalars(
                select(TechnicianSkill)
                .where(TechnicianSkill.technician_id.in_(tech_ids))
                .order_by(TechnicianSkill.technician_id.asc(), TechnicianSkill.skill_code.asc())
            )
        )
        if tech_ids
        else []
    )
    customers = list(
        db.scalars(
            select(Customer)
            .where(Customer.workshop_id == workshop.id)
            .order_by(Customer.customer_code.asc())
        )
    )
    vehicles = list(
        db.scalars(
            select(Vehicle)
            .where(Vehicle.workshop_id == workshop.id)
            .order_by(Vehicle.registration_number.asc())
        )
    )
    jobs = list(
        db.scalars(
            select(Job)
            .where(Job.workshop_id == workshop.id)
            .options(selectinload(Job.job_parts), selectinload(Job.customer_promise))
            .order_by(Job.job_code.asc())
        )
    )
    job_ids = [j.id for j in jobs]
    job_dependencies = list(
        db.scalars(
            select(JobDependency)
            .where(JobDependency.workshop_id == workshop.id)
            .order_by(JobDependency.created_at.asc())
        )
    )
    parts = list(
        db.scalars(
            select(Part).where(Part.workshop_id == workshop.id).order_by(Part.sku.asc())
        )
    )
    job_parts = (
        list(
            db.scalars(
                select(JobPart)
                .where(JobPart.job_id.in_(job_ids))
                .order_by(JobPart.job_id.asc(), JobPart.part_id.asc())
            )
        )
        if job_ids
        else []
    )
    customer_promises = list(
        db.scalars(
            select(CustomerPromise)
            .where(CustomerPromise.workshop_id == workshop.id)
            .order_by(CustomerPromise.promised_at.asc())
        )
    )
    schedule_versions = list(
        db.scalars(
            select(ScheduleVersion)
            .where(ScheduleVersion.workshop_id == workshop.id)
            .order_by(ScheduleVersion.version_number.desc())
        )
    )
    active_version = next(
        (sv for sv in schedule_versions if sv.id == workshop.active_schedule_version_id),
        None,
    )
    assignments = (
        list(
            db.scalars(
                select(Assignment)
                .where(Assignment.schedule_version_id == active_version.id)
                .order_by(Assignment.planned_start_at.asc())
            )
        )
        if active_version is not None
        else []
    )
    disruption_events = list(
        db.scalars(
            select(DisruptionEvent)
            .where(DisruptionEvent.workshop_id == workshop.id)
            .order_by(DisruptionEvent.created_at.desc())
            .limit(50)
        )
    )
    recent_audit_logs = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.workshop_id == workshop.id)
            .order_by(AuditLog.created_at.desc())
            .limit(50)
        )
    )

    # All dashboard metrics are computed directly from DB queries (zero hardcoded counts)
    specialist_skill_count = (
        db.scalar(
            select(func.count(func.distinct(TechnicianSkill.skill_code))).where(
                TechnicianSkill.technician_id.in_(tech_ids),
                TechnicianSkill.skill_category == "specialist",
            )
        )
        or 0
        if tech_ids
        else 0
    )
    scheduled_job_count = (
        db.scalar(
            select(func.count(func.distinct(Assignment.job_id))).where(
                Assignment.schedule_version_id == active_version.id
            )
        )
        or 0
        if active_version is not None
        else 0
    )
    in_progress_jobs = (
        db.scalar(
            select(func.count(Job.id)).where(
                Job.workshop_id == workshop.id,
                Job.reported_state == "in_progress",
            )
        )
        or 0
    )
    completed_jobs = (
        db.scalar(
            select(func.count(Job.id)).where(
                Job.workshop_id == workshop.id,
                Job.reported_state == "completed",
            )
        )
        or 0
    )
    low_stock_parts = (
        db.scalar(
            select(func.count(Part.id)).where(
                Part.workshop_id == workshop.id,
                (Part.quantity_on_hand - Part.reserved_quantity) <= Part.reorder_level,
            )
        )
        or 0
    )
    promises_at_risk = (
        db.scalar(
            select(func.count(CustomerPromise.id)).where(
                CustomerPromise.workshop_id == workshop.id,
                CustomerPromise.planned_state.in_(["at_risk", "breached"]),
            )
        )
        or 0
    )
    open_disruptions = (
        db.scalar(
            select(func.count(DisruptionEvent.id)).where(
                DisruptionEvent.workshop_id == workshop.id,
                DisruptionEvent.status.notin_(["committed", "rejected"]),
            )
        )
        or 0
    )
    total_revenue = db.scalar(
        select(func.coalesce(func.sum(Job.estimated_cost_inr), 0)).where(
            Job.workshop_id == workshop.id,
            Job.planned_state != "cancelled",
        )
    )
    total_revenue_inr = Decimal(str(total_revenue or "0.00")).quantize(Decimal("0.01"))

    metrics = SnapshotMetricsRead(
        total_bays=len(bays),
        active_bays=sum(1 for b in bays if b.is_active),
        total_technicians=len(technicians),
        active_technicians=sum(1 for t in technicians if t.is_active),
        specialist_skill_categories=int(specialist_skill_count),
        total_jobs=len(jobs),
        scheduled_jobs=int(scheduled_job_count),
        in_progress_jobs=int(in_progress_jobs),
        completed_jobs=int(completed_jobs),
        total_parts=len(parts),
        low_stock_parts=int(low_stock_parts),
        promises_at_risk=int(promises_at_risk),
        open_disruptions=int(open_disruptions),
        total_estimated_revenue_inr=total_revenue_inr,
    )

    now_ist: datetime = to_ist(utc_now(), workshop.timezone)  # type: ignore[assignment]
    occupied_bays_count = len({a.bay_id for a in assignments if a.bay_id and a.planned_state != "cancelled"})
    active_jobs_count = sum(1 for j in jobs if j.planned_state != "cancelled" and j.reported_state != "completed")
    delayed_jobs_count = sum(1 for j in jobs if j.reported_state == "delayed" or (j.customer_promise and j.customer_promise.planned_state in ("at_risk", "breached")))
    pending_approvals_count = sum(1 for w in workflow_store.list_workflows(workshop_id=workshop.id) if w.get("current_stage") == "APPROVAL_GATE")

    return WorkshopSnapshotRead(
        snapshot_at=now_ist,
        workshop=workshop,
        active_schedule_version=active_version,
        bays=bays,
        technicians=technicians,
        technician_skills=technician_skills,
        customers=customers,
        vehicles=vehicles,
        jobs=jobs,
        job_dependencies=job_dependencies,
        parts=parts,
        job_parts=job_parts,
        customer_promises=customer_promises,
        assignments=assignments,
        schedule_versions=schedule_versions,
        disruption_events=disruption_events,
        recent_audit_logs=recent_audit_logs,
        metrics=metrics,
        # Flat fields for dashboard consumers
        workshop_id=workshop.id,
        workshop_name=workshop.name,
        total_bays=len(bays),
        occupied_bays=occupied_bays_count,
        total_technicians=len(technicians),
        available_technicians=sum(1 for t in technicians if t.is_active),
        active_jobs=active_jobs_count,
        completed_jobs=int(completed_jobs),
        delayed_jobs=delayed_jobs_count,
        jobs_at_risk=int(promises_at_risk),
        pending_approvals=pending_approvals_count,
        active_disruptions=int(open_disruptions),
        schedule_version=active_version.version_number if active_version else 1,
        last_updated=now_ist.isoformat(),
    )


@router.get("/customers", response_model=list[CustomerRead])
def list_customers(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[Customer]:
    """List workshop customers."""
    return list(
        db.scalars(
            select(Customer)
            .where(Customer.workshop_id == workshop.id)
            .order_by(Customer.customer_code.asc())
        )
    )


@router.get("/vehicles", response_model=list[VehicleRead])
def list_vehicles(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[Vehicle]:
    """List registered Indian vehicles in the workshop."""
    return list(
        db.scalars(
            select(Vehicle)
            .where(Vehicle.workshop_id == workshop.id)
            .order_by(Vehicle.registration_number.asc())
        )
    )


@router.get("/audit-logs", response_model=list[AuditLogRead])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[AuditLog]:
    """Return recent immutable audit log entries for the workshop."""
    return list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.workshop_id == workshop.id)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
    )
