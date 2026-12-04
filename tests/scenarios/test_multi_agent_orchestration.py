"""Integration and Unit test suite for LangGraph Multi-Agent Orchestration, Autonomy, and Governance."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.execution.governance import (
    AutonomyLevel,
    AutonomyPolicyEngine,
    ExecutionGovernanceEngine,
)
from backend.impact.engine import ImpactAnalysisEngine
from backend.notifications.service import NotificationService
from backend.optimizer.scheduler import ScheduleOptimiser
from backend.orchestration.store import workflow_store
from backend.schemas.events import DisruptionEventType
from backend.schemas.optimisation import OptimisationMode
from database.models import DisruptionEvent, Part, ScheduleVersion, Workshop


def test_autonomy_policy_levels(seeded_session: Session) -> None:
    """Verify L1 (always requires approval) vs L2 (permits low-risk auto-execution)."""
    workshop = seeded_session.query(Workshop).one()
    part = seeded_session.query(Part).filter_by(sku="PRT-BRK-PAD").one()

    event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="autonomy-test-01",
        event_type=DisruptionEventType.PART_DELAY.value,
        raw_text="Brake pads delayed 30 minutes",
        normalized_payload={"part_id": part.id, "part_sku": part.sku, "eta_or_duration_minutes": 30},
        validation_status="ACCEPTED",
        status="validated",
    )
    seeded_session.add(event)
    seeded_session.commit()

    report = ImpactAnalysisEngine(seeded_session, workshop).analyze_event_impact(event)
    plan = ScheduleOptimiser(seeded_session, workshop).solve_recovery(event, report, mode=OptimisationMode.STABILITY_AWARE)

    # Level 1 must ALWAYS request manager approval
    l1_decision = AutonomyPolicyEngine.evaluate(plan, autonomy_level=AutonomyLevel.LEVEL_1_ASSIST)
    assert l1_decision.can_auto_execute is False
    assert l1_decision.requires_manager_approval is True

    # Level 2 allows auto-execution for low delay & minimal churn
    l2_decision = AutonomyPolicyEngine.evaluate(plan, autonomy_level=AutonomyLevel.LEVEL_2_CONDITIONAL, max_auto_delay_minutes=60)
    assert l2_decision.can_auto_execute is True
    assert l2_decision.requires_manager_approval is False


def test_stale_schedule_version_rejection(seeded_session: Session) -> None:
    """Execution governance must reject committing a plan generated against a stale schedule version."""
    workshop = seeded_session.query(Workshop).one()
    governance = ExecutionGovernanceEngine(seeded_session, workshop)

    part = seeded_session.query(Part).filter_by(sku="PRT-BRK-PAD").one()
    event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="stale-test-01",
        event_type=DisruptionEventType.PART_DELAY.value,
        normalized_payload={"part_id": part.id, "part_sku": part.sku, "eta_or_duration_minutes": 45},
        validation_status="ACCEPTED",
    )
    seeded_session.add(event)
    seeded_session.commit()

    report = ImpactAnalysisEngine(seeded_session, workshop).analyze_event_impact(event)
    plan = ScheduleOptimiser(seeded_session, workshop).solve_recovery(event, report, mode=OptimisationMode.STABILITY_AWARE)

    # Attempt to commit with wrong/stale expected version
    res = governance.commit_plan(plan, expected_version_id="stale-version-999")
    assert res.success is False
    assert "STALE_PLAN_VERSION" in res.error_message


def test_transactional_commit_and_rollback(seeded_session: Session) -> None:
    """Successful plan commit generates new ScheduleVersion, updates DB, and supports rollback."""
    workshop = seeded_session.query(Workshop).one()
    orig_ver_id = workshop.active_schedule_version_id
    governance = ExecutionGovernanceEngine(seeded_session, workshop)

    part = seeded_session.query(Part).filter_by(sku="PRT-BRK-PAD").one()
    event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="commit-test-01",
        event_type=DisruptionEventType.PART_DELAY.value,
        normalized_payload={"part_id": part.id, "part_sku": part.sku, "eta_or_duration_minutes": 30},
        validation_status="ACCEPTED",
    )
    seeded_session.add(event)
    seeded_session.commit()

    report = ImpactAnalysisEngine(seeded_session, workshop).analyze_event_impact(event)
    plan = ScheduleOptimiser(seeded_session, workshop).solve_recovery(event, report, mode=OptimisationMode.STABILITY_AWARE)

    # Commit
    res = governance.commit_plan(plan, expected_version_id=orig_ver_id, actor_id="test_manager")
    assert res.success is True
    assert res.new_schedule_version_id is not None
    assert workshop.active_schedule_version_id == res.new_schedule_version_id

    # Rollback to original version
    rb_res = governance.rollback_schedule_version(target_version_id=orig_ver_id, reason="Customer cancelled delay")
    assert rb_res.success is True
    assert workshop.active_schedule_version_id == rb_res.new_schedule_version_id


@pytest.mark.anyio
async def test_notification_simulation_adapter() -> None:
    """Notification service must transparently record simulated messages without external claims."""
    service = NotificationService()
    receipt = await service.notify_customer_eta_change(
        customer_name="Ananya Deshmukh",
        customer_phone="+91-98801-22001",
        job_code="JOB-001",
        previous_eta_str="10:30",
        new_eta_str="11:15",
        reason="spare part delivery delay",
    )
    assert receipt.is_simulated is True
    assert receipt.status == "SIMULATED"
    assert "SIMULATED" in receipt.details


def test_full_langgraph_workflow_api(client: TestClient) -> None:
    """Test full LangGraph orchestration lifecycle: Start in L1 (pauses at APPROVAL_GATE) -> Approve -> EXECUTE_PLAN -> COMPLETED."""
    # 1. Start workflow in LEVEL_1_ASSIST
    start_resp = client.post(
        "/api/v1/orchestration/workflows",
        json={
            "raw_text": "Brake pads for KA-01-MJ-4821 arriving 90 minutes late",
            "source_channel": "whatsapp",
            "sender": "Parts Vendor Express",
            "autonomy_level": "LEVEL_1_ASSIST",
        },
    )
    assert start_resp.status_code == 201
    state = start_resp.json()
    wf_id = state["workflow_id"]

    # Verify paused at APPROVAL_GATE
    assert state["current_stage"] == "APPROVAL_GATE"
    assert "VALIDATE_EVENT" in state["stage_history"]
    assert "ANALYSE_IMPACT" in state["stage_history"]
    assert "OPTIMISE_SCHEDULE" in state["stage_history"]
    assert "CHECK_AUTONOMY_POLICY" in state["stage_history"]
    assert state["policy_decision"]["requires_manager_approval"] is True

    # 2. Inspect workflow status endpoint
    status_resp = client.get(f"/api/v1/orchestration/workflows/{wf_id}")
    assert status_resp.status_code == 200
    assert status_resp.json()["workflow_id"] == wf_id

    # 3. Manager grants approval
    approve_resp = client.post(
        f"/api/v1/orchestration/workflows/{wf_id}/approve",
        json={"approved": True, "notes": "Approved by senior service advisor"},
    )
    assert approve_resp.status_code == 200
    approved_state = approve_resp.json()

    assert approved_state["current_stage"] == "COMPLETED"
    assert "EXECUTE_PLAN" in approved_state["stage_history"]
    assert "NOTIFY_RELEVANT_USERS" in approved_state["stage_history"]
    assert approved_state["execution_result"]["success"] is True
