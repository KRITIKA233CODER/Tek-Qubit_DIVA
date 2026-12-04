"""Spare parts inventory CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.deps import apply_partial_update, get_active_workshop, write_audit_log
from backend.schemas.job import PartCreate, PartRead, PartUpdate
from database.models import JobPart, Part, Workshop
from database.session import get_db

router = APIRouter(prefix="/api/v1/parts", tags=["parts"])


def _get_part_or_404(db: Session, workshop_id: str, part_id: str) -> Part:
    part = db.scalar(select(Part).where(Part.id == part_id, Part.workshop_id == workshop_id))
    if part is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Part not found.")
    return part


@router.get("", response_model=list[PartRead])
def list_parts(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[Part]:
    """List spare parts ordered by SKU."""
    return list(
        db.scalars(select(Part).where(Part.workshop_id == workshop.id).order_by(Part.sku.asc()))
    )


@router.post("", response_model=PartRead, status_code=status.HTTP_201_CREATED)
def create_part(
    payload: PartCreate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Part:
    """Create a new spare part SKU."""
    part = Part(workshop_id=workshop.id, **payload.model_dump())
    db.add(part)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Part SKU '{payload.sku}' already exists.",
        ) from exc

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="part.created",
        entity_type="part",
        entity_id=part.id,
        after_state={"sku": part.sku, "quantity_on_hand": part.quantity_on_hand},
    )
    db.commit()
    db.refresh(part)
    return part


@router.get("/{part_id}", response_model=PartRead)
def read_part(
    part_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Part:
    """Return a single spare part."""
    return _get_part_or_404(db, workshop.id, part_id)


@router.patch("/{part_id}", response_model=PartRead)
def update_part(
    part_id: str,
    payload: PartUpdate,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Part:
    """Update part stock, price, ETA, or operational states."""
    part = _get_part_or_404(db, workshop.id, part_id)
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    if updates:
        before, after = apply_partial_update(part, updates)
        write_audit_log(
            db,
            workshop_id=workshop.id,
            actor_type="manager",
            actor_id="api",
            action="part.updated",
            entity_type="part",
            entity_id=part.id,
            before_state=before,
            after_state=after,
        )
        db.commit()
        db.refresh(part)
    return part


@router.delete("/{part_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_part(
    part_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> Response:
    """Delete a part if not referenced by any job bill of materials."""
    part = _get_part_or_404(db, workshop.id, part_id)
    ref_count = db.scalar(select(func.count(JobPart.id)).where(JobPart.part_id == part.id))
    if ref_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete part referenced by existing job requirements.",
        )
    db.delete(part)
    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id="api",
        action="part.deleted",
        entity_type="part",
        entity_id=part.id,
        before_state={"sku": part.sku},
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
