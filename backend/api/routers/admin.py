"""Guarded demo/admin administrative endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.api.deps import require_demo_admin
from backend.schemas.workshop import ResetDemoResponse
from database.seed.indian_workshop import reset_demo_database
from database.session import get_db

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.post("/reset-demo", response_model=ResetDemoResponse)
def reset_demo(
    admin_actor: str = Depends(require_demo_admin),
    db: Session = Depends(get_db),
) -> ResetDemoResponse:
    """Wipe operational state and deterministically re-seed the initial Indian workshop baseline."""
    result = reset_demo_database(db, actor_id=admin_actor)
    return ResetDemoResponse(
        status="reset_complete",
        workshop_id=result["workshop_id"],
        active_schedule_version_id=result["active_schedule_version_id"],
        counts=result["counts"],
    )
