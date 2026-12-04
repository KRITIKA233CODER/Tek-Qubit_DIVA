"""Jobs, job parts, dependencies, and customer promises CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.api.deps import apply_partial_update, get_active_workshop, write_audit_log
from backend.schemas.job import JobCreate, JobRead, JobUpdate
from database.models import (
    Customer,
    CustomerPromise,
    Job,
    JobDependency,
    JobPart,
    Part,
    Vehicle,
    Workshop,
)
from database.session import get_db

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


def _get_job_or_404(db: Session, workshop_id: str, job_id: str) -> Job:
    job = db.scalar(
        select(Job)
        .where(Job.id == job_id, Job.workshop_id == workshop_id)
        .options(selectinload(Job.job_parts), selectinload(Job.customer_promise))
        .execution_options(populate_existing=True)
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return job


@router.get("", response_model=list[JobRead])
def list_jobs(
    priority: str | None = Query(default=None),
    planned_state: str | None = Query(default=None),
    reported_state: str | None = Query(default=None),
    verified_state: str | None = Query(default=None),
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[Job]:
    """List vehicle service jobs with optional operational state filters."""
    stmt = (
        select(Job)
        .where(Job.workshop_id == workshop.id)
        .options(selectinload(Job.job_parts), selectinload(Job.customer_promise))
        .order_by(Job.job_code.asc())
    )
    if priority:
        stmt = stmt.where(Job.priority == priority)
    if planned_state:
        stmt = stmt.where(Job.planned_state == planned_state)
    if reported_state:
        stmt = stmt.where(Job.reported_state == reported_state)
    if verified_state:
        stmt = stmt.where(Job.verified_state == verified_state)
    return list(db.scalars(stmt))


@router.post("", response_model=JobRead, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Job:
    """Create a job with optional part requirements, dependencies, and customer promise."""
    vehicle = db.scalar(
        select(Vehicle).where(Vehicle.id == payload.vehicle_id, Vehicle.workshop_id == workshop.id)
    )
    if vehicle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")

    job_data = payload.model_dump(exclude={"parts", "predecessor_job_ids", "customer_promise"})
    job = Job(workshop_id=workshop.id, **job_data)
    db.add(job)
    try:
        db.flush()
        for jp in payload.parts:
            part = db.scalar(
                select(Part).where(Part.id == jp.part_id, Part.workshop_id == workshop.id)
            )
            if part is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail=f"Part {jp.part_id} not found."
                )
            db.add(JobPart(job_id=job.id, part_id=part.id, quantity_required=jp.quantity_required))

        for pred_id in payload.predecessor_job_ids:
            pred = db.scalar(
                select(Job).where(Job.id == pred_id, Job.workshop_id == workshop.id)
            )
            if pred is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Predecessor job {pred_id} not found.",
                )
            db.add(
                JobDependency(
                    workshop_id=workshop.id,
                    predecessor_job_id=pred.id,
                    successor_job_id=job.id,
                    dependency_type="finish_to_start",
                    min_gap_min=0,
                    is_hard=True,
                )
            )

        if payload.customer_promise is not None:
            customer = db.scalar(
                select(Customer).where(
                    Customer.id == payload.customer_promise.customer_id,
                    Customer.workshop_id == workshop.id,
                )
            )
            if customer is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found."
                )
            db.add(
                CustomerPromise(
                    workshop_id=workshop.id,
                    job_id=job.id,
                    **payload.customer_promise.model_dump(),
                )
            )
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Job code '{payload.job_code}' or constraint conflict.",
        ) from exc

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="job.created",
        entity_type="job",
        entity_id=job.id,
        after_state={"job_code": job.job_code, "priority": job.priority},
    )
    db.commit()
    return _get_job_or_404(db, workshop.id, job.id)


@router.get("/{job_id}", response_model=JobRead)
def read_job(
    job_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Job:
    """Return a single job with parts and customer promise."""
    return _get_job_or_404(db, workshop.id, job_id)


@router.patch("/{job_id}", response_model=JobRead)
def update_job(
    job_id: str,
    payload: JobUpdate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Job:
    """Update job metadata or planned/reported/verified states."""
    job = _get_job_or_404(db, workshop.id, job_id)
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    if updates:
        before, after = apply_partial_update(job, updates)
        write_audit_log(
            db,
            workshop_id=workshop.id,
            actor_type="manager",
            actor_id="api",
            action="job.updated",
            entity_type="job",
            entity_id=job.id,
            before_state=before,
            after_state=after,
        )
        db.commit()
    return _get_job_or_404(db, workshop.id, job.id)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Response:
    """Delete a job unless it is currently in progress or verified in bay."""
    job = _get_job_or_404(db, workshop.id, job_id)
    if job.reported_state == "in_progress" or job.verified_state == "verified_in_bay":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete an in-progress or verified-in-bay job.",
        )
    db.delete(job)
    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="job.deleted",
        entity_type="job",
        entity_id=job.id,
        before_state={"job_code": job.job_code},
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
