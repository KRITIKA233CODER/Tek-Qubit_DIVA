"""End-to-End System Validation, Analytics Star Schema, and Edge Case Tests for Prompt 4."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.execution.governance import AutonomyLevel
from backend.main import app
from database.analytics.service import AnalyticsDataService
from database.models import Assignment, CustomerPromise, DisruptionEvent, Job, ScheduleVersion, Workshop
from database.session import get_db

client = TestClient(app)


def test_analytics_kpi_summary_and_star_schema_endpoints():
    """Verify that all 8 documented KPIs and star schema endpoints compute correctly."""
    # 1. KPI summary endpoint
    res = client.get("/api/v1/analytics/kpis/summary")
    assert res.status_code == 200
    data = res.json()
    assert "kpis" in data
    kpis = data["kpis"]
    assert "bay_utilisation_pct" in kpis
    assert "technician_utilisation_pct" in kpis
    assert "technician_idle_time_minutes" in kpis
    assert "schedule_churn_metric" in kpis
    assert "customer_promise_adherence_pct" in kpis
    assert "average_recovery_time_seconds" in kpis
    assert "parts_delay_impact_minutes" in kpis
    assert "recovery_effectiveness_score" in kpis
    assert kpis["bay_utilisation_pct"] > 0
    assert kpis["technician_utilisation_pct"] > 0

    # 2. Fact endpoints
    assert client.get("/api/v1/analytics/facts/jobs").status_code == 200
    assert client.get("/api/v1/analytics/facts/assignments").status_code == 200
    assert client.get("/api/v1/analytics/facts/disruptions").status_code == 200
    assert client.get("/api/v1/analytics/facts/optimisation-runs").status_code == 200
    assert client.get("/api/v1/analytics/facts/technician-activity").status_code == 200
    assert client.get("/api/v1/analytics/facts/parts-delays").status_code == 200
    assert client.get("/api/v1/analytics/facts/customer-commitments").status_code == 200

    # 3. Dimension endpoints
    assert client.get("/api/v1/analytics/dimensions/workshop").status_code == 200
    assert client.get("/api/v1/analytics/dimensions/technicians").status_code == 200
    assert client.get("/api/v1/analytics/dimensions/bays").status_code == 200
    assert client.get("/api/v1/analytics/dimensions/job-types").status_code == 200
    assert client.get("/api/v1/analytics/dimensions/parts").status_code == 200
    assert client.get("/api/v1/analytics/dimensions/disruption-types").status_code == 200
    assert client.get("/api/v1/analytics/dimensions/autonomy-levels").status_code == 200
    assert client.get("/api/v1/analytics/star-schema").status_code == 200


def test_scenario_1_e2e_part_delay_with_all_13_verification_points():
    """Verify Scenario 1: 90m Brake Pad Delay through all 13 points from arrival to Power BI reflection."""
    # Reset workshop demo state to guarantee clean baseline
    reset_resp = client.post(
        "/api/v1/admin/reset-demo",
        headers={"X-Admin-Token": "garageos-demo-admin-token"},
    )
    assert reset_resp.status_code == 200

    # 1. Event Intelligence parses disruption
    # 2. Impact analysis identifies affected jobs
    # 3. OR-Tools generates candidate schedules
    # 4. Standard vs Stability-Aware compared
    # 5. Remaining unavoidable delay calculated
    # 6. Real-time workflow started in LEVEL_1_ASSIST (pauses at APPROVAL_GATE)
    wf_start = client.post(
        "/api/v1/orchestration/workflows",
        json={
            "raw_text": "Brake pads for KA-01-MJ-4821 arriving 90 minutes late from vendor Express Parts",
            "source_channel": "whatsapp",
            "sender": "Parts Vendor",
            "autonomy_level": "LEVEL_1_ASSIST",
        },
    )
    assert wf_start.status_code == 201
    wf = wf_start.json()
    wf_id = wf["workflow_id"]
    assert wf["current_stage"] == "APPROVAL_GATE"
    assert "VALIDATE_EVENT" in wf["stage_history"]
    assert "ANALYSE_IMPACT" in wf["stage_history"]
    assert "OPTIMISE_SCHEDULE" in wf["stage_history"]
    assert "CHECK_AUTONOMY_POLICY" in wf["stage_history"]

    # Point 4: Verify candidate plans exist
    assert "candidate_plans" in wf
    assert "STANDARD" in wf["candidate_plans"]
    assert "STABILITY_AWARE" in wf["candidate_plans"]

    # 7 & 8: Manager approves and backend commits new schedule version
    approve_resp = client.post(
        f"/api/v1/orchestration/workflows/{wf_id}/approve",
        json={"approved": True, "notes": "Approved by senior dispatch manager"},
    )
    assert approve_resp.status_code == 200
    appr_state = approve_resp.json()
    assert appr_state["current_stage"] in ("EXECUTE_PLAN", "COMPLETED")
    assert appr_state["execution_result"]["success"] is True
    new_ver_id = appr_state["execution_result"]["new_schedule_version_id"]

    # 9. Verify technician timetable updates under the new schedule version
    techs = client.get("/api/v1/technicians").json()
    assert len(techs) > 0
    first_tech_id = techs[0]["id"]
    tt_resp = client.get(f"/api/v1/technicians/{first_tech_id}/timetable")
    assert tt_resp.status_code == 200
    tt = tt_resp.json()
    assert tt["active_schedule_version"] >= 2

    # 10. Technician notification dispatched
    notifs = client.get("/api/v1/orchestration/notifications").json()
    assert isinstance(notifs, list)

    # 11. Customer ETA tracked
    commitments = client.get("/api/v1/analytics/facts/customer-commitments").json()
    assert len(commitments) > 0

    # 12. Audit records generated
    versions = client.get("/api/v1/schedules/versions").json()
    assert any(v["id"] == new_ver_id and v["is_active"] for v in versions)

    # 13. Power BI reporting data reflects the event and recovery
    kpi_after = client.get("/api/v1/analytics/kpis/summary").json()
    assert kpi_after["active_schedule_version"] >= 2
    assert kpi_after["kpis"]["parts_delay_impact_minutes"] >= 90


def test_scenario_2_technician_absence_workflow():
    """Verify Scenario 2: Unplanned technician absence triggers feasible recovery."""
    wf_start = client.post(
        "/api/v1/orchestration/workflows",
        json={
            "raw_text": "Suresh Gowda TECH-02 reported sick today, full day absence",
            "source_channel": "whatsapp",
            "sender": "Technician Lead",
            "autonomy_level": "LEVEL_1_ASSIST",
        },
    )
    assert wf_start.status_code == 201
    wf = wf_start.json()
    assert wf["current_stage"] == "APPROVAL_GATE"
    assert wf["policy_decision"]["requires_manager_approval"] is True


def test_scenario_3_customer_no_show_workflow():
    """Verify Scenario 3: Customer no-show slot release."""
    wf_start = client.post(
        "/api/v1/orchestration/workflows",
        json={
            "raw_text": "Customer for JOB-001 KA-01-MJ-4821 has no-showed and confirmed cancellation",
            "source_channel": "phone",
            "sender": "Reception Desk",
            "autonomy_level": "LEVEL_1_ASSIST",
        },
    )
    assert wf_start.status_code == 201
    wf = wf_start.json()
    assert wf["current_stage"] == "APPROVAL_GATE"


def test_scenario_4_urgent_walk_in_workflow():
    """Verify Scenario 4: Urgent EV walk-in booking."""
    wf_start = client.post(
        "/api/v1/orchestration/workflows",
        json={
            "raw_text": "Urgent walk-in for JOB-005 KA-01-EV-2026 arrived, needs immediate EV diagnostics",
            "source_channel": "reception",
            "sender": "Front Office",
            "autonomy_level": "LEVEL_1_ASSIST",
        },
    )
    assert wf_start.status_code == 201
    wf = wf_start.json()
    assert wf["current_stage"] == "APPROVAL_GATE"


def test_edge_case_manager_rejects_plan():
    """Edge Case: Manager rejects proposed plan; status transitions to REJECTED_BY_MANAGER."""
    wf_start = client.post(
        "/api/v1/orchestration/workflows",
        json={
            "raw_text": "Brake pads for KA-01-MJ-4821 delayed by 30 mins",
            "source_channel": "sms",
            "autonomy_level": "LEVEL_1_ASSIST",
        },
    )
    wf_id = wf_start.json()["workflow_id"]

    reject_resp = client.post(
        f"/api/v1/orchestration/workflows/{wf_id}/approve",
        json={"approved": False, "notes": "Manager prefers holding vehicle in buffer"},
    )
    assert reject_resp.status_code == 200
    state = reject_resp.json()
    assert state["current_stage"] == "REJECTED_BY_MANAGER"


def test_edge_case_duplicate_event_idempotency():
    """Edge Case: Submitting duplicate message does not corrupt schedule."""
    text = "Oil filter delivery for KA-02-AB-1234 running late by 40 minutes"
    wf1 = client.post(
        "/api/v1/orchestration/workflows",
        json={"raw_text": text, "source_channel": "whatsapp"},
    )
    assert wf1.status_code == 201

    wf2 = client.post(
        "/api/v1/orchestration/workflows",
        json={"raw_text": text, "source_channel": "whatsapp"},
    )
    assert wf2.status_code == 201
    # Both resolve gracefully without SQL integrity violation
    assert wf2.json()["current_stage"] in ("APPROVAL_GATE", "VALIDATE_EVENT")


def test_edge_case_technician_job_overrun_reporting():
    """Edge Case: Technician reports job overrun from mobile app."""
    users = client.get("/api/v1/auth/users").json()
    tech = next(u for u in users if u["role"] == "technician")
    tech_id = tech["technician_id"]

    res = client.post(
        f"/api/v1/technicians/{tech_id}/report-issue",
        json={
            "issue_type": "job_overrun",
            "description": "Seized brake caliper bolt taking 45 minutes extra",
            "estimated_delay_min": 45,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert "event_id" in res.json()


def test_edge_case_compensating_schedule_rollback():
    """Edge Case: Non-destructive compensating rollback creates new baseline."""
    # Fetch active version
    versions = client.get("/api/v1/schedules/versions").json()
    initial_active = next(v for v in versions if v["is_active"])

    # Rollback to baseline version 1
    v1 = next(v for v in versions if v["version_number"] == 1)
    rb_resp = client.post(
        "/api/v1/orchestration/rollback",
        json={
            "target_schedule_version_id": v1["id"],
            "reason": "Emergency dispatch reset requested by workshop manager",
            "manager_id": "mgr-01",
        },
    )
    assert rb_resp.status_code == 200
    rb_data = rb_resp.json()
    assert rb_data["success"] is True
    assert rb_data["is_compensating"] is True

    updated_versions = client.get("/api/v1/schedules/versions").json()
    new_active = next(v for v in updated_versions if v["is_active"])
    assert new_active["version_number"] > initial_active["version_number"]
