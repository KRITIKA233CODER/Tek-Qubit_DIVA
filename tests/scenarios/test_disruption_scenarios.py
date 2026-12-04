"""Reproducible Disruption Scenario Suite testing the 4 required workshop disruptions with OR-Tools CP-SAT."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.impact.engine import ImpactAnalysisEngine
from backend.optimizer.scheduler import ScheduleOptimiser
from backend.schemas.events import DisruptionEventType
from backend.schemas.optimisation import OptimisationMode
from database.base import deterministic_id
from database.models import (
    Customer,
    CustomerPromise,
    DisruptionEvent,
    Job,
    JobPart,
    Part,
    ScheduleVersion,
    Technician,
    Vehicle,
    Workshop,
)


def test_scenario_1_part_delay_90_minutes(seeded_session: Session) -> None:
    """Scenario 1: Brake pads (PRT-BRK-PAD) delayed by 90 mins -> dependent job shifts, unaffected jobs remain stable."""
    workshop = seeded_session.query(Workshop).one()
    part = seeded_session.query(Part).filter_by(sku="PRT-BRK-PAD").one()

    event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="scenario-part-delay-90m",
        event_type=DisruptionEventType.PART_DELAY.value,
        raw_text="Vendor delivery for PRT-BRK-PAD brake pads is delayed by 90 minutes",
        normalized_payload={
            "part_id": part.id,
            "part_sku": part.sku,
            "eta_or_duration_minutes": 90,
        },
        validation_status="ACCEPTED",
        status="validated",
    )
    seeded_session.add(event)
    seeded_session.commit()

    # 1. Test Impact Analysis
    impact_engine = ImpactAnalysisEngine(seeded_session, workshop)
    report = impact_engine.analyze_event_impact(event)

    assert "PRT-BRK-PAD" in report.delayed_or_unavailable_parts
    assert "JOB-002" in report.directly_affected_jobs or "JOB-010" in report.directly_affected_jobs

    # 2. Test CP-SAT Solver (Standard vs Stability)
    optimiser = ScheduleOptimiser(seeded_session, workshop)
    plan_std = optimiser.solve_recovery(event, report, mode=OptimisationMode.STANDARD)
    plan_stab = optimiser.solve_recovery(event, report, mode=OptimisationMode.STABILITY_AWARE)

    assert plan_std.solver_status in ("OPTIMAL", "FEASIBLE")
    assert plan_stab.solver_status in ("OPTIMAL", "FEASIBLE")

    # Unaffected jobs like EV Diagnostic (JOB-005, JOB-006) should remain untouched in stability mode
    ev_unchanged = any(u.job_code in ("JOB-005", "JOB-006") for u in plan_stab.unchanged_assignments)
    assert ev_unchanged, "Unaffected jobs should be preserved under schedule stability budget"


def test_scenario_2_specialist_technician_absence(seeded_session: Session) -> None:
    """Scenario 2: Specialist technician Vikram Sharma (TECH-03, EV Specialist) is absent -> backup technician (TECH-06) reallocated."""
    workshop = seeded_session.query(Workshop).one()
    tech3 = seeded_session.query(Technician).filter_by(employee_code="TECH-03").one()

    event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="scenario-tech-absence-tech03",
        event_type=DisruptionEventType.TECHNICIAN_ABSENCE.value,
        raw_text="EV Specialist Vikram Sharma is absent today due to family emergency",
        normalized_payload={
            "technician_id": tech3.id,
            "technician_code": tech3.employee_code,
        },
        validation_status="ACCEPTED",
        status="validated",
    )
    seeded_session.add(event)
    seeded_session.commit()

    # 1. Impact Analysis
    impact_engine = ImpactAnalysisEngine(seeded_session, workshop)
    report = impact_engine.analyze_event_impact(event)

    assert "TECH-03" in report.directly_affected_technicians
    assert "JOB-005" in report.directly_affected_jobs
    assert "JOB-006" in report.directly_affected_jobs

    # 2. CP-SAT Solver must reassign EV jobs to backup specialist TECH-06 without violating skill constraints
    optimiser = ScheduleOptimiser(seeded_session, workshop)
    plan = optimiser.solve_recovery(event, report, mode=OptimisationMode.STABILITY_AWARE)

    assert plan.solver_status in ("OPTIMAL", "FEASIBLE")

    # Verify no job is assigned to absent TECH-03
    for chg in plan.changed_assignments:
        assert chg.new_technician_code != "TECH-03"
    for unchg in plan.unchanged_assignments:
        assert unchg.technician_code != "TECH-03"

    # Verify EV job JOB-005 got assigned to qualified backup TECH-06
    job5_change = next((c for c in plan.changed_assignments if c.job_code == "JOB-005"), None)
    assert job5_change is not None
    assert job5_change.new_technician_code == "TECH-06"


def test_scenario_3_customer_no_show_slot_released(seeded_session: Session) -> None:
    """Scenario 3: Morning customer no-shows (JOB-001) -> bay freed and schedule compresses cleanly."""
    workshop = seeded_session.query(Workshop).one()
    job1 = seeded_session.query(Job).filter_by(job_code="JOB-001").one()

    event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="scenario-no-show-job001",
        event_type=DisruptionEventType.CUSTOMER_NO_SHOW.value,
        raw_text="Customer for JOB-001 has no-showed and confirmed cancellation",
        normalized_payload={
            "job_id": job1.id,
            "job_code": job1.job_code,
        },
        validation_status="ACCEPTED",
        status="validated",
    )
    seeded_session.add(event)
    seeded_session.commit()

    impact_engine = ImpactAnalysisEngine(seeded_session, workshop)
    report = impact_engine.analyze_event_impact(event)

    assert "JOB-001" in report.directly_affected_jobs

    optimiser = ScheduleOptimiser(seeded_session, workshop)
    plan = optimiser.solve_recovery(event, report, mode=OptimisationMode.STABILITY_AWARE)

    assert plan.solver_status in ("OPTIMAL", "FEASIBLE")
    # JOB-001 should not be in proposed active schedule
    all_assigned_codes = [c.job_code for c in plan.changed_assignments] + [u.job_code for u in plan.unchanged_assignments]
    assert "JOB-001" not in all_assigned_codes


def test_scenario_4_urgent_walk_in_specialist_attention(seeded_session: Session) -> None:
    """Scenario 4: Urgent walk-in arrives requiring specialist attention -> slot allocated without breaking existing in-progress or committed promises."""
    workshop = seeded_session.query(Workshop).one()
    cust = seeded_session.query(Customer).first()
    veh = seeded_session.query(Vehicle).first()

    walk_in = Job(
        id=deterministic_id("job:WALK-IN-001"),
        workshop_id=workshop.id,
        vehicle_id=veh.id,
        job_code="JOB-WALK-01",
        title="Urgent EV High-Voltage Diagnostic Walk-In",
        description="Urgent walk-in inspection",
        job_type="ev_battery_diag",
        required_skill_code="ev_hv_diagnostics",
        min_skill_level=3,
        required_bay_type="ev_diagnostics",
        estimated_duration_min=60,
        priority="critical",
        priority_weight=50,
        estimated_cost_inr=Decimal("3500.00"),
        is_walk_in=True,
    )
    seeded_session.add(walk_in)
    seeded_session.commit()

    event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="scenario-walk-in-ev",
        event_type=DisruptionEventType.URGENT_WALK_IN.value,
        raw_text="Urgent walk-in: Tata Nexon EV needs immediate high-voltage battery scan",
        normalized_payload={
            "job_id": walk_in.id,
            "job_code": walk_in.job_code,
        },
        validation_status="ACCEPTED",
        status="validated",
    )
    seeded_session.add(event)
    seeded_session.commit()

    impact_engine = ImpactAnalysisEngine(seeded_session, workshop)
    report = impact_engine.analyze_event_impact(event)

    optimiser = ScheduleOptimiser(seeded_session, workshop)
    plan = optimiser.solve_recovery(event, report, mode=OptimisationMode.STANDARD)

    assert plan.solver_status in ("OPTIMAL", "FEASIBLE")

    # Verify walk-in was scheduled into compatible EV Bay (BAY-04) and with qualified EV tech
    walk_chg = next((c for c in plan.changed_assignments if c.job_code == "JOB-WALK-01"), None)
    assert walk_chg is not None
    assert walk_chg.new_bay_code == "BAY-04"
    assert walk_chg.new_technician_code in ("TECH-03", "TECH-06")


def test_optimisation_api_compare_endpoint(client: TestClient) -> None:
    """Integration test verifying POST /api/v1/optimisation/compare returns structured comparison JSON."""
    # 1. Ingest disruption event
    ingest_resp = client.post(
        "/api/v1/events",
        json={
            "raw_text": "Brake pads for KA-01-MJ-4821 arriving 90 minutes late",
            "source_channel": "whatsapp",
            "sender": "Parts Vendor",
        },
    )
    assert ingest_resp.status_code == 202
    event_id = ingest_resp.json()["id"]

    # 2. Call /api/v1/optimisation/compare
    comp_resp = client.post(
        "/api/v1/optimisation/compare",
        json={
            "event_id": event_id,
            "expand_scope_if_infeasible": True,
            "time_limit_seconds": 5.0,
        },
    )
    assert comp_resp.status_code == 200
    data = comp_resp.json()

    assert "impact_report" in data
    assert "plans" in data
    assert "STANDARD" in data["plans"]
    assert "STABILITY_AWARE" in data["plans"]
    assert data["plans"]["STANDARD"]["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert data["plans"]["STABILITY_AWARE"]["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert "recommended_plan" in data
    assert "comparison_summary" in data
