"""LangGraph Multi-Agent Orchestration Workflow with Conditional State Transitions."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, Literal, TypedDict

from langgraph.graph import END, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.agents.event_extractor import get_llm_extractor
from backend.events.validator import DeterministicEventValidator
from backend.execution.governance import (
    AutonomyLevel,
    AutonomyPolicyDecision,
    AutonomyPolicyEngine,
    ExecutionGovernanceEngine,
    ExecutionResult,
)
from backend.impact.engine import ImpactAnalysisEngine
from backend.notifications.service import NotificationService
from backend.optimizer.scheduler import ScheduleOptimiser
from backend.realtime import broadcast_event_sync
from backend.schemas.events import (
    DeterministicValidationResult,
    EventSourceMetadata,
    ExtractedEventPayload,
    ValidationOutcome,
)
from backend.schemas.optimisation import (
    ImpactReport,
    OptimisationMode,
    SchedulePlanProposal,
)
from database.models import DisruptionEvent, Workshop
from database.session import SessionLocal


class WorkflowState(TypedDict, total=False):
    """Persistent state dictionary passed through LangGraph agents."""

    workflow_id: str
    workshop_id: str
    raw_text: str
    source_channel: str
    sender: str | None
    idempotency_key: str
    autonomy_level: str

    # Agent 1: Event Intelligence
    extracted_payload: dict[str, Any]
    validation_result: dict[str, Any]
    validation_outcome: str
    event_id: str | None

    # Agent 2: Impact Analysis
    impact_report: dict[str, Any]

    # Agent 3: Schedule Optimisation
    proposed_plan: dict[str, Any]
    candidate_plans: dict[str, Any]
    solver_status: str

    # Agent 4: Policy & Execution
    policy_decision: dict[str, Any]
    manager_approval_granted: bool
    manager_approval_notes: str | None
    execution_result: dict[str, Any]
    notifications_dispatched: list[dict[str, Any]]

    # Supervisor tracking
    current_stage: str
    stage_history: list[str]
    error: str | None


# Node 1: Event Intelligence Agent
def validate_event_node(state: WorkflowState) -> dict[str, Any]:
    with SessionLocal() as db:
        workshop = db.scalar(select(Workshop).where(Workshop.id == state["workshop_id"]))
        if not workshop:
            return {"error": "Workshop not found", "current_stage": "FAILED"}

        extractor = get_llm_extractor()
        source = EventSourceMetadata(channel=state.get("source_channel", "whatsapp"), sender=state.get("sender"))

        # Run extraction
        loop = asyncio.new_event_loop()
        extracted = loop.run_until_complete(extractor.extract(state["raw_text"], source))
        loop.close()

        validator = DeterministicEventValidator(db, workshop)
        val_result = validator.validate(extracted, state["raw_text"])

        # Check if event was already created
        ev = None
        if state.get("event_id"):
            ev = db.scalar(select(DisruptionEvent).where(DisruptionEvent.id == state["event_id"]))
        if not ev and state.get("idempotency_key"):
            ev = db.scalar(
                select(DisruptionEvent).where(
                    DisruptionEvent.workshop_id == workshop.id,
                    DisruptionEvent.idempotency_key == state["idempotency_key"],
                )
            )

        if not ev:
            ev = DisruptionEvent(
                workshop_id=workshop.id,
                idempotency_key=state.get("idempotency_key") or f"wf-evt-{uuid.uuid4().hex[:8]}",
                event_type=extracted.event_type.value,
                source_channel=state.get("source_channel", "whatsapp"),
                raw_text=state["raw_text"],
                raw_payload={"raw_text": state["raw_text"]},
                extracted_payload=extracted.model_dump(mode="json"),
                normalized_payload=val_result.resolved_entities.model_dump(mode="json"),
                validation_result=val_result.model_dump(mode="json"),
                validation_status=val_result.outcome.value,
                extraction_confidence=extracted.confidence,
                status="validated" if val_result.outcome == ValidationOutcome.ACCEPTED else "rejected",
                base_schedule_version_id=workshop.active_schedule_version_id,
            )
            db.add(ev)
            db.commit()
            db.refresh(ev)

        history = state.get("stage_history", []) + ["VALIDATE_EVENT"]
        return {
            "event_id": ev.id,
            "extracted_payload": extracted.model_dump(mode="json"),
            "validation_result": val_result.model_dump(mode="json"),
            "validation_outcome": val_result.outcome.value,
            "current_stage": "VALIDATE_EVENT",
            "stage_history": history,
        }


# Node 2: Impact Analysis Agent
def analyse_impact_node(state: WorkflowState) -> dict[str, Any]:
    with SessionLocal() as db:
        workshop = db.scalar(select(Workshop).where(Workshop.id == state["workshop_id"]))
        event = db.scalar(select(DisruptionEvent).where(DisruptionEvent.id == state["event_id"]))

        engine = ImpactAnalysisEngine(db, workshop)
        report = engine.analyze_event_impact(event)

        broadcast_event_sync("recovery.started", {
            "workflow_id": state.get("workflow_id"),
            "event_id": state.get("event_id"),
            "affected_jobs_count": len(report.directly_affected_jobs) + len(report.downstream_affected_jobs),
        })
        history = state.get("stage_history", []) + ["ANALYSE_IMPACT"]
        return {
            "impact_report": report.model_dump(mode="json"),
            "current_stage": "ANALYSE_IMPACT",
            "stage_history": history,
        }


# Node 3: Schedule Optimisation Agent
def optimise_schedule_node(state: WorkflowState) -> dict[str, Any]:
    with SessionLocal() as db:
        workshop = db.scalar(select(Workshop).where(Workshop.id == state["workshop_id"]))
        event = db.scalar(select(DisruptionEvent).where(DisruptionEvent.id == state["event_id"]))
        report = ImpactReport.model_validate(state["impact_report"])

        optimiser = ScheduleOptimiser(db, workshop)
        # Solve Standard & Stability-Aware
        plan_std = optimiser.solve_recovery(event, report, mode=OptimisationMode.STANDARD)
        plan_stab = optimiser.solve_recovery(event, report, mode=OptimisationMode.STABILITY_AWARE)

        # Default recommendation
        selected_plan = plan_stab if plan_stab.solver_status in ("OPTIMAL", "FEASIBLE") else plan_std

        broadcast_event_sync("recovery.plan_generated", {
            "workflow_id": state.get("workflow_id"),
            "solver_status": selected_plan.solver_status,
            "jobs_delayed": len(selected_plan.changed_assignments),
        })

        history = state.get("stage_history", []) + ["OPTIMISE_SCHEDULE"]
        return {
            "proposed_plan": selected_plan.model_dump(mode="json"),
            "candidate_plans": {
                "STANDARD": plan_std.model_dump(mode="json"),
                "STABILITY_AWARE": plan_stab.model_dump(mode="json"),
            },
            "solver_status": selected_plan.solver_status,
            "current_stage": "OPTIMISE_SCHEDULE",
            "stage_history": history,
        }


# Node 4: Autonomy Policy Gate
def check_autonomy_policy_node(state: WorkflowState) -> dict[str, Any]:
    plan = SchedulePlanProposal.model_validate(state["proposed_plan"])
    level_str = state.get("autonomy_level", AutonomyLevel.LEVEL_1_ASSIST.value)
    level = AutonomyLevel(level_str)

    decision = AutonomyPolicyEngine.evaluate(plan, autonomy_level=level)
    history = state.get("stage_history", []) + ["CHECK_AUTONOMY_POLICY"]
    return {
        "policy_decision": decision.model_dump(mode="json"),
        "current_stage": "CHECK_AUTONOMY_POLICY",
        "stage_history": history,
    }


# Node 5: Approval Gate (Wait for manager if approval required)
def approval_gate_node(state: WorkflowState) -> dict[str, Any]:
    broadcast_event_sync("approval.required", {
        "workflow_id": state.get("workflow_id"),
        "event_id": state.get("event_id"),
    })
    history = state.get("stage_history", []) + ["APPROVAL_GATE"]
    return {
        "current_stage": "APPROVAL_GATE",
        "stage_history": history,
    }


# Node 6: Execution Agent
def execute_plan_node(state: WorkflowState) -> dict[str, Any]:
    with SessionLocal() as db:
        workshop = db.scalar(select(Workshop).where(Workshop.id == state["workshop_id"]))
        plan = SchedulePlanProposal.model_validate(state["proposed_plan"])
        governance = ExecutionGovernanceEngine(db, workshop)

        expected_ver = plan.schedule_version_id
        res = governance.commit_plan(
            plan=plan,
            expected_version_id=expected_ver,
            actor_id="execution_agent" if state["policy_decision"]["can_auto_execute"] else "manager",
            approval_notes=state.get("manager_approval_notes"),
        )

        if res.success:
            broadcast_event_sync("recovery.executed", {
                "workflow_id": state.get("workflow_id"),
                "new_schedule_version_id": res.new_schedule_version_id,
            })
            broadcast_event_sync("schedule.updated", {
                "schedule_version_id": res.new_schedule_version_id,
                "reason": "Recovery plan executed",
            })

        history = state.get("stage_history", []) + ["EXECUTE_PLAN"]
        return {
            "execution_result": res.model_dump(mode="json"),
            "current_stage": "EXECUTE_PLAN" if res.success else "EXECUTION_FAILED",
            "stage_history": history,
            "error": res.error_message if not res.success else None,
        }


# Node 7: Notification Node
def notify_users_node(state: WorkflowState) -> dict[str, Any]:
    service = NotificationService()
    dispatched = []

    plan = SchedulePlanProposal.model_validate(state["proposed_plan"])
    loop = asyncio.new_event_loop()

    # Notify affected customers
    for cust in plan.affected_customers:
        receipt = loop.run_until_complete(
            service.notify_customer_eta_change(
                customer_name=cust.customer_name,
                customer_phone=cust.customer_phone,
                job_code=cust.job_code,
                previous_eta_str=cust.promised_at.strftime("%H:%M"),
                new_eta_str=cust.estimated_delivery_at.strftime("%H:%M"),
                reason="schedule re-optimisation",
            )
        )
        dispatched.append(receipt.model_dump(mode="json"))

    # Notify changed technicians
    for chg in plan.changed_assignments:
        receipt = loop.run_until_complete(
            service.notify_technician_assignment(
                tech_name=chg.new_technician_code,
                tech_phone="+91-98450-XXXXX",
                job_code=chg.job_code,
                bay_code=chg.new_bay_code,
                start_time_str=chg.new_start_at.strftime("%H:%M"),
                end_time_str=chg.new_end_at.strftime("%H:%M"),
            )
        )
        dispatched.append(receipt.model_dump(mode="json"))

    loop.close()

    if plan.affected_customers:
        broadcast_event_sync("customer_eta.changed", {
            "affected_customers_count": len(plan.affected_customers),
        })

    history = state.get("stage_history", []) + ["NOTIFY_RELEVANT_USERS"]
    return {
        "notifications_dispatched": dispatched,
        "current_stage": "COMPLETED",
        "stage_history": history,
    }


# Conditional Edge Evaluators
def route_after_validation(state: WorkflowState) -> Literal["ANALYSE_IMPACT", "END"]:
    outcome = state.get("validation_outcome")
    if outcome == "ACCEPTED":
        return "ANALYSE_IMPACT"
    return "END"


def route_after_optimisation(state: WorkflowState) -> Literal["CHECK_AUTONOMY_POLICY", "END"]:
    status = state.get("solver_status")
    if status in ("OPTIMAL", "FEASIBLE"):
        return "CHECK_AUTONOMY_POLICY"
    return "END"


def route_after_policy(state: WorkflowState) -> Literal["EXECUTE_PLAN", "APPROVAL_GATE"]:
    decision = state.get("policy_decision", {})
    if decision.get("can_auto_execute") or state.get("manager_approval_granted"):
        return "EXECUTE_PLAN"
    return "APPROVAL_GATE"


def route_after_execution(state: WorkflowState) -> Literal["NOTIFY_RELEVANT_USERS", "END"]:
    res = state.get("execution_result", {})
    if res.get("success"):
        return "NOTIFY_RELEVANT_USERS"
    return "END"


def build_orchestrator_graph() -> StateGraph:
    """Build the compiled LangGraph stateful multi-agent workflow."""
    workflow = StateGraph(WorkflowState)

    workflow.add_node("VALIDATE_EVENT", validate_event_node)
    workflow.add_node("ANALYSE_IMPACT", analyse_impact_node)
    workflow.add_node("OPTIMISE_SCHEDULE", optimise_schedule_node)
    workflow.add_node("CHECK_AUTONOMY_POLICY", check_autonomy_policy_node)
    workflow.add_node("APPROVAL_GATE", approval_gate_node)
    workflow.add_node("EXECUTE_PLAN", execute_plan_node)
    workflow.add_node("NOTIFY_RELEVANT_USERS", notify_users_node)

    workflow.set_entry_point("VALIDATE_EVENT")

    workflow.add_conditional_edges(
        "VALIDATE_EVENT",
        route_after_validation,
        {"ANALYSE_IMPACT": "ANALYSE_IMPACT", "END": END},
    )

    workflow.add_edge("ANALYSE_IMPACT", "OPTIMISE_SCHEDULE")

    workflow.add_conditional_edges(
        "OPTIMISE_SCHEDULE",
        route_after_optimisation,
        {"CHECK_AUTONOMY_POLICY": "CHECK_AUTONOMY_POLICY", "END": END},
    )

    workflow.add_conditional_edges(
        "CHECK_AUTONOMY_POLICY",
        route_after_policy,
        {"EXECUTE_PLAN": "EXECUTE_PLAN", "APPROVAL_GATE": "APPROVAL_GATE"},
    )

    workflow.add_conditional_edges(
        "APPROVAL_GATE",
        lambda s: "EXECUTE_PLAN" if s.get("manager_approval_granted") else "END",
        {"EXECUTE_PLAN": "EXECUTE_PLAN", "END": END},
    )

    workflow.add_conditional_edges(
        "EXECUTE_PLAN",
        route_after_execution,
        {"NOTIFY_RELEVANT_USERS": "NOTIFY_RELEVANT_USERS", "END": END},
    )

    workflow.add_edge("NOTIFY_RELEVANT_USERS", END)

    return workflow.compile()
