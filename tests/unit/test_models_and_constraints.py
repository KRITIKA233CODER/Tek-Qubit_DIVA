"""Unit tests for SQLAlchemy relationships, constraints, Alembic migrations, and truth states."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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
from database.seed.indian_workshop import seed_indian_workshop
from database.session import build_engine

EXPECTED_TABLES = {
    "workshops",
    "technicians",
    "technician_skills",
    "bays",
    "customers",
    "vehicles",
    "jobs",
    "job_dependencies",
    "parts",
    "job_parts",
    "assignments",
    "customer_promises",
    "schedule_versions",
    "disruption_events",
    "audit_logs",
}


def test_alembic_upgrade_and_downgrade_creates_all_15_tables(tmp_path: Path) -> None:
    """Alembic migrations must cleanly create and tear down all 15 Phase 1 tables."""
    db_path = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_path}"

    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    engine = build_engine(db_url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.issubset(tables)
    finally:
        engine.dispose()

    command.downgrade(alembic_cfg, "base")
    engine = build_engine(db_url)
    try:
        tables_after = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.isdisjoint(tables_after)
    finally:
        engine.dispose()


def test_assignment_requires_schedule_version(seeded_session: Session) -> None:
    """Every schedule assignment must belong to a valid ScheduleVersion."""
    workshop = seeded_session.query(Workshop).one()
    job = seeded_session.query(Job).first()
    bay = seeded_session.query(Bay).first()
    tech = seeded_session.query(Technician).first()
    assert job and bay and tech

    bad_assignment = Assignment(
        workshop_id=workshop.id,
        schedule_version_id="non-existent-version-id",
        job_id=job.id,
        bay_id=bay.id,
        technician_id=tech.id,
        planned_start_at=datetime(2026, 11, 28, 16, 0, tzinfo=timezone.utc),
        planned_end_at=datetime(2026, 11, 28, 17, 0, tzinfo=timezone.utc),
    )
    seeded_session.add(bad_assignment)
    with pytest.raises(IntegrityError):
        seeded_session.flush()
    seeded_session.rollback()


def test_unique_and_check_constraints(seeded_session: Session) -> None:
    """Verify unique constraints and check constraints across core entities."""
    workshop = seeded_session.query(Workshop).one()
    bay = seeded_session.query(Bay).first()
    job = seeded_session.query(Job).first()
    assert bay and job

    # Duplicate bay code in same workshop fails
    dup_bay = Bay(
        workshop_id=workshop.id,
        code=bay.code,
        name="Duplicate Bay",
        bay_type="general_service",
        supported_job_types=["periodic_service"],
    )
    seeded_session.add(dup_bay)
    with pytest.raises(IntegrityError):
        seeded_session.flush()
    seeded_session.rollback()

    # Self-loop dependency fails check constraint
    self_dep = JobDependency(
        workshop_id=workshop.id,
        predecessor_job_id=job.id,
        successor_job_id=job.id,
    )
    seeded_session.add(self_dep)
    with pytest.raises(IntegrityError):
        seeded_session.flush()
    seeded_session.rollback()

    # Negative part quantity fails check constraint
    bad_part = Part(
        workshop_id=workshop.id,
        sku="PRT-BAD-01",
        name="Invalid Part",
        category="misc",
        unit_price_inr=Decimal("100.00"),
        quantity_on_hand=-1,
    )
    seeded_session.add(bad_part)
    with pytest.raises(IntegrityError):
        seeded_session.flush()
    seeded_session.rollback()


def test_planned_reported_verified_states_remain_independent(seeded_session: Session) -> None:
    """Mutating reported_state or verified_state must not alter planned_state."""
    job = seeded_session.query(Job).filter_by(job_code="JOB-001").one()
    assignment = (
        seeded_session.query(Assignment)
        .filter_by(job_id=job.id)
        .one()
    )
    assert job.planned_state == "scheduled"
    assert job.reported_state == "not_started"
    assert job.verified_state == "unverified"

    job.reported_state = "in_progress"
    assignment.reported_state = "in_progress"
    assignment.verified_state = "verified_in_bay"
    seeded_session.commit()
    seeded_session.refresh(job)
    seeded_session.refresh(assignment)

    assert job.planned_state == "scheduled"
    assert job.reported_state == "in_progress"
    assert job.verified_state == "unverified"
    assert assignment.planned_state == "scheduled"
    assert assignment.reported_state == "in_progress"
    assert assignment.verified_state == "verified_in_bay"


def test_disruption_event_and_audit_relationships(seeded_session: Session) -> None:
    """Verify DisruptionEvent idempotency and linkage to ScheduleVersion & AuditLog."""
    workshop = seeded_session.query(Workshop).one()
    sv1 = seeded_session.query(ScheduleVersion).one()

    event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="evt-part-delay-001",
        event_type="part_delay",
        source_channel="whatsapp",
        raw_payload={"text": "Clutch kit delayed 2 hours"},
        normalized_payload={"part_sku": "PRT-CLU-KIT", "delay_min": 120},
        status="received",
        base_schedule_version_id=sv1.id,
    )
    seeded_session.add(event)
    seeded_session.flush()

    audit = AuditLog(
        workshop_id=workshop.id,
        actor_type="system",
        actor_id="event_ingestor",
        action="disruption.received",
        entity_type="disruption_event",
        entity_id=event.id,
        schedule_version_id=sv1.id,
        after_state={"status": "received"},
    )
    seeded_session.add(audit)
    seeded_session.commit()

    assert event.base_schedule_version.id == sv1.id
    assert len(workshop.disruption_events) == 1

    # Duplicate idempotency_key for the same workshop must be rejected
    dup_event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="evt-part-delay-001",
        event_type="part_delay",
        source_channel="api",
    )
    seeded_session.add(dup_event)
    with pytest.raises(IntegrityError):
        seeded_session.flush()
    seeded_session.rollback()
