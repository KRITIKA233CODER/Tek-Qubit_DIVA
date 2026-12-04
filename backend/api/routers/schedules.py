"""ScheduleVersion and Assignment CRUD endpoints with version-enforced invariants."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.api.deps import apply_partial_update, get_active_workshop, write_audit_log
from backend.schemas.schedule import (
    AssignmentCreate,
    AssignmentRead,
    AssignmentUpdate,
    ScheduleVersionCreate,
    ScheduleVersionDetailRead,
    ScheduleVersionRead,
    ScheduleVersionUpdate,
)
from database.models import (
    Assignment,
    Bay,
    Job,
    ScheduleVersion,
    Technician,
    Workshop,
)
from database.session import get_db

router = APIRouter(prefix="/api/v1", tags=["schedules"])


def _get_version_or_404(db: Session, workshop_id: str, version_id: str) -> ScheduleVersion:
    sv = db.scalar(
        select(ScheduleVersion)
        .where(ScheduleVersion.id == version_id, ScheduleVersion.workshop_id == workshop_id)
        .options(selectinload(ScheduleVersion.assignments))
    )
    if sv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="ScheduleVersion not found."
        )
    return sv


def _get_assignment_or_404(db: Session, workshop_id: str, assignment_id: str) -> Assignment:
    assignment = db.scalar(
        select(Assignment).where(Assignment.id == assignment_id, Assignment.workshop_id == workshop_id)
    )
    if assignment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")
    return assignment


@router.get("/schedule-versions", response_model=list[ScheduleVersionRead])
@router.get("/versions", response_model=list[ScheduleVersionRead])
@router.get("/schedules/versions", response_model=list[ScheduleVersionRead])
def list_schedule_versions(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[ScheduleVersion]:
    """List schedule versions ordered newest first."""
    return list(
        db.scalars(
            select(ScheduleVersion)
            .where(ScheduleVersion.workshop_id == workshop.id)
            .order_by(ScheduleVersion.version_number.desc())
        )
    )


@router.post("/schedule-versions", response_model=ScheduleVersionRead, status_code=status.HTTP_201_CREATED)
def create_schedule_version(
    payload: ScheduleVersionCreate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> ScheduleVersion:
    """Create a new schedule version (initially inactive unless explicitly activated)."""
    max_ver = db.scalar(
        select(func.coalesce(func.max(ScheduleVersion.version_number), 0)).where(
            ScheduleVersion.workshop_id == workshop.id
        )
    )
    next_ver = int(max_ver or 0) + 1
    parent_id = payload.parent_version_id or workshop.active_schedule_version_id
    if parent_id is not None:
        parent = db.scalar(
            select(ScheduleVersion).where(
                ScheduleVersion.id == parent_id, ScheduleVersion.workshop_id == workshop.id
            )
        )
        if parent is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Parent schedule version not found."
            )

    sv = ScheduleVersion(
        workshop_id=workshop.id,
        version_number=next_ver,
        parent_version_id=parent_id,
        label=payload.label,
        status=payload.status if payload.status != "active" else "draft",
        is_active=False,
        solver_status=payload.solver_status,
        stability_score=payload.stability_score,
        total_delay_min=payload.total_delay_min,
        created_by=payload.created_by,
    )
    db.add(sv)
    db.flush()
    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id=payload.created_by,
        action="schedule_version.created",
        entity_type="schedule_version",
        entity_id=sv.id,
        schedule_version_id=sv.id,
        after_state={"version_number": sv.version_number, "label": sv.label, "status": sv.status},
    )
    db.commit()
    db.refresh(sv)
    return sv


@router.get("/schedule-versions/{version_id}", response_model=ScheduleVersionDetailRead)
def read_schedule_version(
    version_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> ScheduleVersion:
    """Return a schedule version and all assignments belonging to it."""
    return _get_version_or_404(db, workshop.id, version_id)


@router.patch("/schedule-versions/{version_id}", response_model=ScheduleVersionRead)
def update_schedule_version(
    version_id: str,
    payload: ScheduleVersionUpdate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> ScheduleVersion:
    """Update a schedule version or safely activate it with optimistic version check."""
    sv = _get_version_or_404(db, workshop.id, version_id)

    if payload.activate:
        if (
            payload.expected_active_version_id is not None
            and payload.expected_active_version_id != workshop.active_schedule_version_id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "VERSION_CONFLICT",
                    "message": "Expected active schedule_version_id does not match current active version.",
                    "expected_version_id": payload.expected_active_version_id,
                    "active_version_id": workshop.active_schedule_version_id,
                },
            )
        prev_active_id = workshop.active_schedule_version_id
        if prev_active_id and prev_active_id != sv.id:
            prev_sv = db.scalar(select(ScheduleVersion).where(ScheduleVersion.id == prev_active_id))
            if prev_sv is not None:
                prev_sv.is_active = False
                prev_sv.status = "superseded"
        sv.is_active = True
        sv.status = "active"
        workshop.active_schedule_version_id = sv.id
        write_audit_log(
            db,
            workshop_id=workshop.id,
            actor_type="manager",
            actor_id="api",
            action="schedule_version.activated",
            entity_type="schedule_version",
            entity_id=sv.id,
            schedule_version_id=sv.id,
            before_state={"active_schedule_version_id": prev_active_id},
            after_state={"active_schedule_version_id": sv.id, "version_number": sv.version_number},
        )
    else:
        updates = payload.model_dump(
            exclude={"activate", "expected_active_version_id"},
            exclude_unset=True,
            exclude_none=True,
        )
        if updates:
            before, after = apply_partial_update(sv, updates)
            write_audit_log(
                db,
                workshop_id=workshop.id,
                actor_type="manager",
                actor_id="api",
                action="schedule_version.updated",
                entity_type="schedule_version",
                entity_id=sv.id,
                schedule_version_id=sv.id,
                before_state=before,
                after_state=after,
            )

    db.commit()
    db.refresh(sv)
    return sv


@router.get("/assignments", response_model=list[AssignmentRead])
@router.get("/schedules/assignments", response_model=list[AssignmentRead])
def list_assignments(
    schedule_version_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[Assignment]:
    """List assignments for the specified or active schedule version."""
    target_version_id = schedule_version_id or workshop.active_schedule_version_id
    if target_version_id is None:
        return []
    return list(
        db.scalars(
            select(Assignment)
            .where(
                Assignment.workshop_id == workshop.id,
                Assignment.schedule_version_id == target_version_id,
            )
            .order_by(Assignment.planned_start_at.asc())
        )
    )


@router.get("/schedules/versions/{version_id}/assignments", response_model=list[AssignmentRead])
def list_version_assignments(
    version_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[Assignment]:
    """List assignments for a specific schedule version."""
    return list(
        db.scalars(
            select(Assignment)
            .where(
                Assignment.workshop_id == workshop.id,
                Assignment.schedule_version_id == version_id,
            )
            .order_by(Assignment.planned_start_at.asc())
        )
    )


@router.post("/assignments", response_model=AssignmentRead, status_code=status.HTTP_201_CREATED)
def create_assignment(
    payload: AssignmentCreate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Assignment:
    """Create a schedule assignment strictly tied to an existing ScheduleVersion."""
    if payload.planned_end_at <= payload.planned_start_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="planned_end_at must be after planned_start_at.",
        )

    sv = db.scalar(
        select(ScheduleVersion).where(
            ScheduleVersion.id == payload.schedule_version_id,
            ScheduleVersion.workshop_id == workshop.id,
        )
    )
    if sv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="ScheduleVersion not found."
        )
    job = db.scalar(
        select(Job).where(Job.id == payload.job_id, Job.workshop_id == workshop.id)
    )
    bay = db.scalar(
        select(Bay).where(Bay.id == payload.bay_id, Bay.workshop_id == workshop.id)
    )
    tech = db.scalar(
        select(Technician).where(
            Technician.id == payload.technician_id, Technician.workshop_id == workshop.id
        )
    )
    if job is None or bay is None or tech is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced job, bay, or technician does not exist in this workshop.",
        )

    assignment = Assignment(workshop_id=workshop.id, **payload.model_dump())
    db.add(assignment)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Job already has an assignment in this schedule_version_id.",
        ) from exc

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="assignment.created",
        entity_type="assignment",
        entity_id=assignment.id,
        schedule_version_id=sv.id,
        after_state={"job_id": job.id, "bay_id": bay.id, "technician_id": tech.id},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


@router.get("/assignments/{assignment_id}", response_model=AssignmentRead)
def read_assignment(
    assignment_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Assignment:
    """Return a single assignment."""
    return _get_assignment_or_404(db, workshop.id, assignment_id)


@router.patch("/assignments/{assignment_id}", response_model=AssignmentRead)
def update_assignment(
    assignment_id: str,
    payload: AssignmentUpdate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Assignment:
    """Update an assignment's resource, window, or operational truth states."""
    assignment = _get_assignment_or_404(db, workshop.id, assignment_id)
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    new_start = updates.get("planned_start_at", assignment.planned_start_at)
    new_end = updates.get("planned_end_at", assignment.planned_end_at)
    if new_end <= new_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="planned_end_at must be after planned_start_at.",
        )
    if updates:
        before, after = apply_partial_update(assignment, updates)
        write_audit_log(
            db,
            workshop_id=workshop.id,
            actor_type="manager",
            actor_id="api",
            action="assignment.updated",
            entity_type="assignment",
            entity_id=assignment.id,
            schedule_version_id=assignment.schedule_version_id,
            before_state=before,
            after_state=after,
        )
        db.commit()
        db.refresh(assignment)
    return assignment


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assignment(
    assignment_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Response:
    """Delete an assignment unless it is locked or currently in progress."""
    assignment = _get_assignment_or_404(db, workshop.id, assignment_id)
    if assignment.is_locked or assignment.reported_state == "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a locked or in-progress assignment.",
        )
    db.delete(assignment)
    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="assignment.deleted",
        entity_type="assignment",
        entity_id=assignment.id,
        schedule_version_id=assignment.schedule_version_id,
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
