"""Shared FastAPI dependencies, audit logging, and security guards."""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from database.models import AuditLog, Workshop
from database.session import get_db


def get_active_workshop(db: Session = Depends(get_db)) -> Workshop:
    """Return the active workshop or raise 404 if the database has not been seeded."""
    workshop = db.scalar(select(Workshop).order_by(Workshop.created_at.asc()))
    if workshop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No workshop found. Run seed or POST /api/v1/admin/reset-demo first.",
        )
    return workshop


def require_demo_admin(
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> str:
    """Guard destructive demo-reset operations behind environment and admin-token checks."""
    settings = get_settings()
    if not settings.allow_demo_reset or settings.env.lower() not in {"demo", "dev", "development", "test"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo reset is disabled in this environment.",
        )
    if not x_admin_token or not secrets.compare_digest(x_admin_token, settings.admin_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid X-Admin-Token.",
        )
    return "admin"


def serialize_fields(obj: Any, fields: list[str]) -> dict[str, Any]:
    """Extract JSON-safe snapshot dict for audit before/after state."""
    out: dict[str, Any] = {}
    for field in fields:
        val = getattr(obj, field)
        if hasattr(val, "isoformat"):
            out[field] = val.isoformat()
        elif val is not None and not isinstance(val, (str, int, float, bool, list, dict)):
            out[field] = str(val)
        else:
            out[field] = val
    return out


def apply_partial_update(obj: Any, update_data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Apply non-null partial fields and return (before_state, after_state)."""
    fields = list(update_data.keys())
    before = serialize_fields(obj, fields)
    for key, val in update_data.items():
        setattr(obj, key, val)
    after = serialize_fields(obj, fields)
    return before, after


def write_audit_log(
    db: Session,
    *,
    workshop_id: str,
    actor_type: str,
    actor_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    schedule_version_id: str | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an audit log entry inside the current DB transaction."""
    entry = AuditLog(
        workshop_id=workshop_id,
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        schedule_version_id=schedule_version_id,
        before_state=before_state,
        after_state=after_state,
        metadata_json=metadata_json,
    )
    db.add(entry)
    return entry
