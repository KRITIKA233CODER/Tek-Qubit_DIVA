"""FastAPI router for LangGraph multi-agent orchestration, approval gates, and workflow live status."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.api.deps import get_active_workshop
from backend.execution.governance import (
    ExecutionGovernanceEngine,
    ExecutionResult,
)
from backend.orchestration.store import workflow_store
from backend.orchestration.workflow import WorkflowState
from database.models import Workshop
from database.session import get_db

router = APIRouter(prefix="/api/v1/orchestration", tags=["orchestration"])


class WorkflowStartRequest(BaseModel):
    raw_text: str = Field(min_length=2, max_length=4000)
    source_channel: str = Field(default="whatsapp")
    sender: str | None = None
    autonomy_level: str = Field(default="LEVEL_1_ASSIST", pattern="^(LEVEL_1_ASSIST|LEVEL_2_CONDITIONAL|LEVEL_3_POLICY)$")


class WorkflowApprovalRequest(BaseModel):
    approved: bool
    notes: str | None = None
    actor_id: str = "workshop_manager"


class RollbackRequest(BaseModel):
    target_version_id: str | None = None
    target_schedule_version_id: str | None = None
    reason: str = "Manual manager rollback"
    actor_id: str | None = None
    manager_id: str | None = None


@router.post("/workflows", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
def start_orchestration_workflow(
    payload: WorkflowStartRequest,
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Start a full autonomous multi-agent workflow from a raw human disruption message."""
    initial = workflow_store.create_workflow(
        workshop_id=workshop.id,
        raw_text=payload.raw_text,
        source_channel=payload.source_channel,
        sender=payload.sender,
        autonomy_level=payload.autonomy_level,
    )
    # Execute workflow until completion or approval pause
    executed_state = workflow_store.run_step(initial["workflow_id"])
    return executed_state


@router.get("/workflows/{workflow_id}", response_model=dict[str, Any])
def get_workflow_status(
    workflow_id: str,
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Inspect live workflow state, current stage, agent outputs, and approval status."""
    state = workflow_store.get_workflow(workflow_id)
    if not state or state.get("workshop_id") != workshop.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")
    return state


@router.post("/workflows/{workflow_id}/approve", response_model=dict[str, Any])
def approve_or_reject_workflow_plan(
    workflow_id: str,
    payload: WorkflowApprovalRequest,
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Manager approval gate to execute or reject a proposed recovery plan."""
    state = workflow_store.get_workflow(workflow_id)
    if not state or state.get("workshop_id") != workshop.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")

    res = workflow_store.approve_and_resume(
        workflow_id=workflow_id,
        approved=payload.approved,
        notes=payload.notes,
    )
    return res


@router.get("/workflows", response_model=list[dict[str, Any]])
def list_orchestration_workflows(
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    """List recent orchestration workflows for this workshop."""
    return workflow_store.list_workflows(workshop_id=workshop.id)


@router.get("/notifications", response_model=list[dict[str, Any]])
def list_dispatched_notifications(
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    """Return all dispatched notification receipts from executed workflows."""
    workflows = workflow_store.list_workflows(workshop_id=workshop.id)
    notifications: list[dict[str, Any]] = []
    for wf in workflows:
        notifs = wf.get("notifications_dispatched") or []
        notifications.extend(notifs)
    return notifications


@router.post("/rollback", response_model=dict[str, Any])
def rollback_schedule(
    payload: RollbackRequest,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Compensating transaction: revert active workshop schedule to a previous version."""
    governance = ExecutionGovernanceEngine(db=db, workshop=workshop)
    target_id = payload.target_version_id or payload.target_schedule_version_id
    if not target_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Target version ID must be provided.")
    actor = payload.actor_id or payload.manager_id or "workshop_manager"
    result = governance.rollback_schedule_version(
        target_version_id=target_id,
        actor_id=actor,
        reason=payload.reason,
    )
    if not result.success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result.error_message)
    data = result.model_dump(mode="json")
    data["is_compensating"] = True
    return data
