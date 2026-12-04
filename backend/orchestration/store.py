"""In-memory & SQLite-backed persistence store for LangGraph orchestration workflow states."""

from __future__ import annotations

import uuid
from typing import Any

from backend.orchestration.workflow import WorkflowState, build_orchestrator_graph


class WorkflowPersistenceStore:
    """Stores workflow states for pause/resume, approval gates, and live UI polling."""

    def __init__(self):
        self._store: dict[str, WorkflowState] = {}
        self.orchestrator = build_orchestrator_graph()

    def create_workflow(
        self,
        workshop_id: str,
        raw_text: str,
        source_channel: str = "whatsapp",
        sender: str | None = None,
        autonomy_level: str = "LEVEL_1_ASSIST",
    ) -> WorkflowState:
        wf_id = f"wf-{uuid.uuid4().hex[:12]}"
        initial_state: WorkflowState = {
            "workflow_id": wf_id,
            "workshop_id": workshop_id,
            "raw_text": raw_text,
            "source_channel": source_channel,
            "sender": sender,
            "idempotency_key": f"key-{wf_id}",
            "autonomy_level": autonomy_level,
            "current_stage": "INITIALIZED",
            "stage_history": ["INITIALIZED"],
            "manager_approval_granted": False,
        }
        self._store[wf_id] = initial_state
        return initial_state

    def get_workflow(self, workflow_id: str) -> WorkflowState | None:
        return self._store.get(workflow_id)

    def list_workflows(self, workshop_id: str | None = None) -> list[WorkflowState]:
        if workshop_id:
            return [w for w in self._store.values() if w.get("workshop_id") == workshop_id]
        return list(self._store.values())

    def run_step(self, workflow_id: str) -> WorkflowState:
        state = self._store.get(workflow_id)
        if not state:
            raise ValueError(f"Workflow {workflow_id} not found.")

        # Run through the LangGraph engine
        new_state = self.orchestrator.invoke(state)
        self._store[workflow_id] = new_state
        return new_state

    def approve_and_resume(
        self,
        workflow_id: str,
        approved: bool = True,
        notes: str | None = None,
    ) -> WorkflowState:
        state = self._store.get(workflow_id)
        if not state:
            raise ValueError(f"Workflow {workflow_id} not found.")

        state["manager_approval_granted"] = approved
        state["manager_approval_notes"] = notes or ("Approved by manager" if approved else "Rejected by manager")

        if approved:
            # Continue execution from APPROVAL_GATE to EXECUTE_PLAN
            new_state = self.orchestrator.invoke(state)
            self._store[workflow_id] = new_state
            return new_state
        else:
            state["current_stage"] = "REJECTED_BY_MANAGER"
            state["stage_history"].append("REJECTED_BY_MANAGER")
            self._store[workflow_id] = state
            return state


workflow_store = WorkflowPersistenceStore()
