"""Technician and skill-matrix CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.api.deps import apply_partial_update, get_active_workshop, write_audit_log
from backend.schemas.technician import (
    TechnicianCreate,
    TechnicianRead,
    TechnicianSkillUpsert,
    TechnicianUpdate,
)
from database.models import Assignment, Technician, TechnicianSkill, Workshop
from database.session import get_db

router = APIRouter(prefix="/api/v1/technicians", tags=["technicians"])


def _get_tech_or_404(db: Session, workshop_id: str, technician_id: str) -> Technician:
    tech = db.scalar(
        select(Technician)
        .where(Technician.id == technician_id, Technician.workshop_id == workshop_id)
        .options(selectinload(Technician.skills))
        .execution_options(populate_existing=True)
    )
    if tech is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Technician not found.")
    return tech


@router.get("", response_model=list[TechnicianRead])
def list_technicians(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[Technician]:
    """List technicians and their skill matrix entries."""
    return list(
        db.scalars(
            select(Technician)
            .where(Technician.workshop_id == workshop.id)
            .options(selectinload(Technician.skills))
            .order_by(Technician.employee_code.asc())
        )
    )


@router.post("", response_model=TechnicianRead, status_code=status.HTTP_201_CREATED)
def create_technician(
    payload: TechnicianCreate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Technician:
    """Create a technician and optional skill matrix entries."""
    if payload.shift_end <= payload.shift_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="shift_end must be after shift_start.",
        )

    tech_data = payload.model_dump(exclude={"skills"})
    tech = Technician(workshop_id=workshop.id, **tech_data)
    db.add(tech)
    try:
        db.flush()
        for skill in payload.skills:
            db.add(TechnicianSkill(technician_id=tech.id, **skill.model_dump()))
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Technician '{payload.employee_code}' or duplicate skill already exists.",
        ) from exc

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="technician.created",
        entity_type="technician",
        entity_id=tech.id,
        after_state={"employee_code": tech.employee_code, "full_name": tech.full_name},
    )
    db.commit()
    return _get_tech_or_404(db, workshop.id, tech.id)


@router.get("/{technician_id}", response_model=TechnicianRead)
def read_technician(
    technician_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Technician:
    """Return a single technician with skills."""
    return _get_tech_or_404(db, workshop.id, technician_id)


@router.patch("/{technician_id}", response_model=TechnicianRead)
def update_technician(
    technician_id: str,
    payload: TechnicianUpdate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Technician:
    """Update technician shift, rate, active flag, or operational states."""
    tech = _get_tech_or_404(db, workshop.id, technician_id)
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    new_start = updates.get("shift_start", tech.shift_start)
    new_end = updates.get("shift_end", tech.shift_end)
    if new_end <= new_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="shift_end must be after shift_start.",
        )
    if updates:
        before, after = apply_partial_update(tech, updates)
        write_audit_log(
            db,
            workshop_id=workshop.id,
            actor_type="manager",
            actor_id="api",
            action="technician.updated",
            entity_type="technician",
            entity_id=tech.id,
            before_state=before,
            after_state=after,
        )
        db.commit()
    return _get_tech_or_404(db, workshop.id, tech.id)


@router.put("/{technician_id}/skills", response_model=TechnicianRead)
def upsert_technician_skills(
    technician_id: str,
    skills: list[TechnicianSkillUpsert],
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Technician:
    """Replace or upsert skill matrix entries for a technician."""
    tech = _get_tech_or_404(db, workshop.id, technician_id)
    existing_by_code = {s.skill_code: s for s in tech.skills}
    for item in skills:
        if item.skill_code in existing_by_code:
            row = existing_by_code[item.skill_code]
            row.skill_name = item.skill_name
            row.skill_category = item.skill_category
            row.proficiency_level = item.proficiency_level
            row.is_certified = item.is_certified
        else:
            db.add(TechnicianSkill(technician_id=tech.id, **item.model_dump()))
    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="technician_skills.upserted",
        entity_type="technician",
        entity_id=tech.id,
        after_state={"skills": [s.skill_code for s in skills]},
    )
    db.commit()
    return _get_tech_or_404(db, workshop.id, tech.id)


@router.delete("/{technician_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_technician(
    technician_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Response:
    """Delete a technician if not referenced by existing assignments."""
    tech = _get_tech_or_404(db, workshop.id, technician_id)
    assignment_count = db.scalar(
        select(func.count(Assignment.id)).where(Assignment.technician_id == tech.id)
    )
    if assignment_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete technician referenced by existing schedule assignments.",
        )
    db.delete(tech)
    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="technician.deleted",
        entity_type="technician",
        entity_id=tech.id,
        before_state={"employee_code": tech.employee_code},
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
