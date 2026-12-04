"""Authentication and Role-Based Access endpoints."""

from __future__ import annotations

from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.api.deps import get_active_workshop
from database.models import Technician, Workshop
from database.session import get_db

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = ""
    password: str = "demo123"
    role: Literal["manager", "technician", "admin"] = "manager"
    technician_id: str | None = None


class UserProfile(BaseModel):
    id: str
    name: str
    username: str
    role: Literal["manager", "technician", "admin"]
    technician_id: str | None = None
    employee_code: str | None = None
    workshop_id: str
    workshop_name: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfile


class DemoUser(BaseModel):
    id: str
    name: str
    username: str
    role: Literal["manager", "technician", "admin"]
    technician_id: str | None = None
    employee_code: str | None = None
    description: str


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> LoginResponse:
    """Authenticate a user into GARAGEOS (supporting Manager, Technician, or Admin role)."""
    # In demo mode, accept standard demo roles or valid technician IDs
    if payload.role == "technician":
        tech: Technician | None = None
        if payload.technician_id:
            tech = db.scalar(
                select(Technician).where(
                    Technician.id == payload.technician_id,
                    Technician.workshop_id == workshop.id,
                )
            )
        elif payload.username:
            tech = db.scalar(
                select(Technician).where(
                    (Technician.employee_code == payload.username)
                    | (Technician.full_name.ilike(f"%{payload.username}%")),
                    Technician.workshop_id == workshop.id,
                )
            )

        if not tech:
            # Fallback to first active technician in the workshop
            tech = db.scalar(
                select(Technician)
                .where(Technician.workshop_id == workshop.id, Technician.is_active.is_(True))
                .order_by(Technician.employee_code.asc())
            )

        if not tech:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No technician found in the active workshop.",
            )

        user = UserProfile(
            id=tech.id,
            name=tech.full_name,
            username=tech.employee_code,
            role="technician",
            technician_id=tech.id,
            employee_code=tech.employee_code,
            workshop_id=workshop.id,
            workshop_name=workshop.name,
        )
        return LoginResponse(access_token=f"tech_{tech.id}", user=user)

    if payload.role == "admin":
        user = UserProfile(
            id="admin-01",
            name="System Administrator",
            username=payload.username or "admin",
            role="admin",
            workshop_id=workshop.id,
            workshop_name=workshop.name,
        )
        return LoginResponse(access_token="admin_token_garageos", user=user)

    # Default Manager
    user = UserProfile(
        id="mgr-01",
        name="Vikram Malhotra (Workshop Manager)",
        username=payload.username or "manager",
        role="manager",
        workshop_id=workshop.id,
        workshop_name=workshop.name,
    )
    return LoginResponse(access_token="mgr_token_garageos", user=user)


@router.get("/users", response_model=list[DemoUser])
def list_demo_users(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[DemoUser]:
    """List available demo roles and technicians for seamless one-click role switching."""
    users: list[DemoUser] = [
        DemoUser(
            id="mgr-01",
            name="Vikram Malhotra",
            username="manager",
            role="manager",
            description="Chief Workshop Dispatch Manager - Full Operational Oversight & Recovery Control",
        ),
        DemoUser(
            id="admin-01",
            name="System Administrator",
            username="admin",
            role="admin",
            description="System Admin - Governance, Audit Logs & Platform Settings",
        ),
    ]

    techs = db.scalars(
        select(Technician)
        .where(Technician.workshop_id == workshop.id)
        .options(selectinload(Technician.skills))
        .order_by(Technician.employee_code.asc())
    ).all()

    for tech in techs:
        skills_summary = ", ".join([f"{s.skill_name} (L{s.proficiency_level})" for s in tech.skills])
        users.append(
            DemoUser(
                id=tech.id,
                name=tech.full_name,
                username=tech.employee_code,
                role="technician",
                technician_id=tech.id,
                employee_code=tech.employee_code,
                description=f"Technician {tech.employee_code} • {skills_summary}",
            )
        )

    return users
