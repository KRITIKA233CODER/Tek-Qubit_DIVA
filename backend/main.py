"""GARAGEOS FastAPI entrypoint (Phase 1: Operational Digital Twin & Persistence)."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from backend.api.routers import (
    admin,
    analytics,
    auth,
    bays,
    events,
    jobs,
    optimisation,
    orchestration,
    parts,
    schedules,
    technician_actions,
    technicians,
    websocket,
    workshop,
)
from backend.config import get_settings
from backend.schemas.workshop import HealthResponse
from database.seed.indian_workshop import seed_indian_workshop
from database.session import SessionLocal, engine, get_db


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Ensure deterministic baseline seed is present on startup when schema is migrated."""
    settings = get_settings()
    if settings.auto_seed_on_startup:
        inspector = inspect(engine)
        if inspector.has_table("workshops"):
            with SessionLocal() as db:
                seed_indian_workshop(db)
    yield


app = FastAPI(
    title="GARAGEOS API",
    version="0.1.0",
    description="GARAGEOS: Autonomous Appointment and Dispatch Orchestrator",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(workshop.router)
app.include_router(bays.router)
app.include_router(technicians.router)
app.include_router(technician_actions.router)
app.include_router(jobs.router)
app.include_router(parts.router)
app.include_router(schedules.router)
app.include_router(events.router)
app.include_router(optimisation.router)
app.include_router(orchestration.router)
app.include_router(analytics.router)
app.include_router(websocket.router)
app.include_router(admin.router)


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify API and database connectivity."""
    db.execute(text("SELECT 1"))
    settings = get_settings()
    return HealthResponse(status="ok", database="connected", timezone=settings.timezone)
