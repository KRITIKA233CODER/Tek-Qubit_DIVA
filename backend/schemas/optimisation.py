"""Pydantic schemas for Impact Analysis, OR-Tools CP-SAT Optimisation, and Plan Comparison."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.workshop import ISTModel


class OptimisationMode(str, Enum):
    """Supported recovery optimisation modes."""

    STANDARD = "STANDARD"  # Operational recovery first, lower churn penalty
    STABILITY_AWARE = "STABILITY_AWARE"  # Minimise churn and preserve unaffected schedule


class ImpactedCustomer(BaseModel):
    """Customer whose delivery promise is at risk or breached."""

    customer_id: str
    customer_name: str
    customer_phone: str
    job_id: str
    job_code: str
    promised_at: datetime
    estimated_delivery_at: datetime
    delay_minutes: int
    sla_penalty_inr: float
    tier: str


class ImpactReport(ISTModel):
    """Traceable, deterministic operational impact report generated from NetworkX graph."""

    event_id: str | None = None
    event_type: str
    root_cause: str
    directly_affected_jobs: list[str] = Field(default_factory=list)
    downstream_affected_jobs: list[str] = Field(default_factory=list)
    directly_affected_technicians: list[str] = Field(default_factory=list)
    directly_affected_bays: list[str] = Field(default_factory=list)
    delayed_or_unavailable_parts: list[str] = Field(default_factory=list)
    affected_customers: list[ImpactedCustomer] = Field(default_factory=list)
    estimated_capacity_loss_minutes: int = 0
    estimated_idle_time_increase_minutes: int = 0
    recommended_optimisation_scope: str = "AFFECTED_SUBGRAPH"  # "AFFECTED_SUBGRAPH" or "ENTIRE_WORKSHOP"
    scope_job_ids: list[str] = Field(default_factory=list)
    graph_node_count: int = 0
    graph_edge_count: int = 0


class StabilityBudget(BaseModel):
    """Schedule stability budget weights and penalty breakdown."""

    technician_change_weight: float = Field(default=50.0, description="Penalty for reassigning technician")
    bay_change_weight: float = Field(default=30.0, description="Penalty for reassigning bay")
    start_time_movement_weight_per_min: float = Field(default=2.0, description="Penalty per minute shifted")
    total_technician_changes: int = 0
    total_bay_changes: int = 0
    total_start_time_movement_minutes: int = 0
    calculated_stability_penalty: float = 0.0


class ObjectiveBreakdown(BaseModel):
    """Transparent breakdown of objective components for plan trade-off explanation."""

    customer_delay_penalty: float = 0.0
    stability_penalty: float = 0.0
    technician_idle_penalty: float = 0.0
    bay_idle_penalty: float = 0.0
    overtime_penalty: float = 0.0
    workload_imbalance_penalty: float = 0.0
    total_objective_score: float = 0.0


class ChangedAssignment(ISTModel):
    """Detailed before-and-after view of a modified job assignment."""

    job_id: str
    job_code: str
    job_title: str
    previous_bay_id: str | None
    previous_bay_code: str | None
    new_bay_id: str
    new_bay_code: str
    previous_technician_id: str | None
    previous_technician_code: str | None
    new_technician_id: str
    new_technician_code: str
    previous_start_at: datetime | None
    previous_end_at: datetime | None
    new_start_at: datetime
    new_end_at: datetime
    start_time_delta_minutes: int
    bay_changed: bool
    technician_changed: bool
    reason: str


class UnchangedAssignment(ISTModel):
    """Job assignment that remained untouched (demonstrating stability)."""

    job_id: str
    job_code: str
    bay_code: str
    technician_code: str
    start_at: datetime
    end_at: datetime


class SchedulePlanProposal(ISTModel):
    """Complete candidate schedule repair plan computed by OR-Tools CP-SAT."""

    plan_id: str
    mode: OptimisationMode
    schedule_version_id: str | None = None
    solver_status: str  # "OPTIMAL", "FEASIBLE", "INFEASIBLE"
    solve_duration_ms: float
    objective_score: float
    objective_breakdown: ObjectiveBreakdown
    stability_budget: StabilityBudget
    changed_assignments: list[ChangedAssignment] = Field(default_factory=list)
    unchanged_assignments: list[UnchangedAssignment] = Field(default_factory=list)
    affected_jobs: list[str] = Field(default_factory=list)
    affected_customers: list[ImpactedCustomer] = Field(default_factory=list)
    remaining_unavoidable_delay_minutes: int = 0
    explanation: str


class PlanComparisonResponse(ISTModel):
    """Side-by-side comparison of Standard Recovery vs Stability-Aware Recovery."""

    event_id: str | None = None
    impact_report: ImpactReport
    plans: dict[str, SchedulePlanProposal]  # "STANDARD": ..., "STABILITY_AWARE": ...
    recommended_plan: str
    comparison_summary: str


class RecoveryRequest(BaseModel):
    """API request to trigger impact analysis and schedule re-optimisation."""

    model_config = ConfigDict(extra="forbid")

    event_id: str | None = None
    expand_scope_if_infeasible: bool = True
    time_limit_seconds: float = Field(default=5.0, ge=1.0, le=60.0)
    stability_technician_weight: float | None = None
    stability_bay_weight: float | None = None
    stability_minute_weight: float | None = None
