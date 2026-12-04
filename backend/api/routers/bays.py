"""Bay CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.deps import apply_partial_update, get_active_workshop, write_audit_log
from backend.schemas.workshop import BayCreate, BayRead, BayUpdate
from database.models import Assignment, Bay, Workshop
from database.session import get_db

router = APIRouter(prefix="/api/v1/bays", tags=["bays"])


def _get_bay_or_404(db: Session, workshop_id: str, bay_id: str) -> Bay:
    bay = db.scalar(select(Bay).where(Bay.id == bay_id, Bay.workshop_id == workshop_id))
    if bay is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bay not found.")
    return bay


@router.get("", response_model=list[BayRead])
def list_bays(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[Bay]:
    """List all bays ordered by code."""
    return list(
        db.scalars(select(Bay).where(Bay.workshop_id == workshop.id).order_by(Bay.code.asc()))
    )


@router.post("", response_model=BayRead, status_code=status.HTTP_201_CREATED)
def create_bay(
    payload: BayCreate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Bay:
    """Create a new workshop bay."""
    bay = Bay(workshop_id=workshop.id, **payload.model_dump())
    db.add(bay)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Bay code '{payload.code}' already exists in this workshop.",
        ) from exc

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="bay.created",
        entity_type="bay",
        entity_id=bay.id,
        after_state={"code": bay.code, "bay_type": bay.bay_type},
    )
    db.commit()
    db.refresh(bay)
    return bay


@router.get("/{bay_id}", response_model=BayRead)
def read_bay(
    bay_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Bay:
    """Return a single bay."""
    return _get_bay_or_404(db, workshop.id, bay_id)


@router.patch("/{bay_id}", response_model=BayRead)
def update_bay(
    bay_id: str,
    payload: BayUpdate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Bay:
    """Update bay properties or planned/reported/verified states."""
    bay = _get_bay_or_404(db, workshop.id, bay_id)
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    if updates:
        before, after = apply_partial_update(bay, updates)
        write_audit_log(
            db,
            workshop_id=workshop.id,
            actor_type="manager",
            actor_id="api",
            action="bay.updated",
            entity_type="bay",
            entity_id=bay.id,
            before_state=before,
            after_state=after,
        )
        db.commit()
        db.refresh(bay)
    return bay


@router.delete("/{bay_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bay(
    bay_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Response:
    """Delete a bay if it has no schedule assignments."""
    bay = _get_bay_or_404(db, workshop.id, bay_id)
    assignment_count = db.scalar(
        select(func.count(Assignment.id)).where(Assignment.bay_id == bay.id)
    )
    if assignment_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete bay referenced by existing schedule assignments.",
        )
    db.delete(bay)
    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="bay.deleted",
        entity_type="bay",
        entity_id=bay.id,
        before_state={"code": bay.code},
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
