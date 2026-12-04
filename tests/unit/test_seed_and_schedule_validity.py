"""Unit tests for seed determinism, baseline counts, and hard-constraint validity."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from database.models import (
    Assignment,
    Bay,
    Customer,
    CustomerPromise,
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
from database.seed.indian_workshop import reset_demo_database, seed_indian_workshop
from database.seed.validator import validate_schedule_version


def test_seed_contains_exact_workshop_scenario_counts(seeded_session: Session) -> None:
    """Baseline dataset must match the exact 5-bay, 6-tech, 10-job, 8-part, 2-specialist spec."""
    workshop = seeded_session.query(Workshop).one()
    assert workshop.timezone == "Asia/Kolkata"
    assert workshop.currency == "INR"
    assert workshop.active_schedule_version_id is not None

    assert seeded_session.query(Bay).count() == 5
    assert seeded_session.query(Technician).count() == 6
    assert seeded_session.query(Job).count() == 10
    assert seeded_session.query(Part).count() == 8
    assert seeded_session.query(CustomerPromise).count() == 10
    assert seeded_session.query(JobDependency).count() == 3
    assert seeded_session.query(ScheduleVersion).count() == 1
    assert seeded_session.query(Assignment).count() == 10
    assert seeded_session.query(Customer).count() == 7
    assert seeded_session.query(Vehicle).count() == 7
    assert seeded_session.query(JobPart).count() >= 8

    specialist_codes = {
        row[0]
        for row in seeded_session.query(TechnicianSkill.skill_code)
        .filter_by(skill_category="specialist")
        .distinct()
        .all()
    }
    assert specialist_codes == {"ev_hv_diagnostics", "adas_ecu_calibration"}


def test_seeded_initial_schedule_is_feasible(seeded_session: Session) -> None:
    """Initial Schedule Version 1 must pass every deterministic hard constraint."""
    workshop = seeded_session.query(Workshop).one()
    assert workshop.active_schedule_version_id is not None

    result = validate_schedule_version(seeded_session, workshop.active_schedule_version_id)
    assert result.is_valid, f"Unexpected violations: {result.violations}"
    assert result.checked_assignments == 10


def test_validator_detects_hard_constraint_violations(seeded_session: Session) -> None:
    """Hard-constraint validator must reject overlapping bays, bad skills, and broken DAGs."""
    workshop = seeded_session.query(Workshop).one()
    sv_id = workshop.active_schedule_version_id
    assert sv_id is not None

    # Move JOB-004 earlier so it overlaps JOB-003 on BAY-03 and violates dependency
    job4 = seeded_session.query(Job).filter_by(job_code="JOB-004").one()
    assign4 = seeded_session.query(Assignment).filter_by(job_id=job4.id).one()
    assign4.planned_start_at = assign4.planned_start_at - timedelta(minutes=90)
    assign4.planned_end_at = assign4.planned_end_at - timedelta(minutes=90)
    seeded_session.flush()

    result = validate_schedule_version(seeded_session, sv_id)
    assert not result.is_valid
    assert any("double-booked" in v or "Dependency" in v for v in result.violations)
    seeded_session.rollback()


def test_reset_demo_is_strictly_deterministic(db_session: Session) -> None:
    """Repeated demo resets must yield identical IDs, attributes, and assignments."""
    seed_indian_workshop(db_session)

    def capture_state(session: Session) -> dict[str, object]:
        ws = session.query(Workshop).one()
        bays = [(b.id, b.code, b.bay_type) for b in session.query(Bay).order_by(Bay.code).all()]
        techs = [
            (t.id, t.employee_code, str(t.hourly_rate_inr), t.shift_start.isoformat())
            for t in session.query(Technician).order_by(Technician.employee_code).all()
        ]
        jobs = [
            (j.id, j.job_code, j.estimated_duration_min, str(j.estimated_cost_inr))
            for j in session.query(Job).order_by(Job.job_code).all()
        ]
        assignments = [
            (
                a.id,
                a.schedule_version_id,
                a.job_id,
                a.bay_id,
                a.technician_id,
                a.planned_start_at.isoformat(),
                a.planned_end_at.isoformat(),
            )
            for a in session.query(Assignment).order_by(Assignment.id).all()
        ]
        return {
            "workshop_id": ws.id,
            "active_version": ws.active_schedule_version_id,
            "bays": bays,
            "techs": techs,
            "jobs": jobs,
            "assignments": assignments,
        }

    first_state = capture_state(db_session)

    # Mutate some data before resetting
    bay1 = db_session.query(Bay).filter_by(code="BAY-01").one()
    bay1.reported_state = "occupied"
    db_session.commit()

    reset_demo_database(db_session, actor_id="test_runner")
    second_state = capture_state(db_session)

    assert first_state == second_state
