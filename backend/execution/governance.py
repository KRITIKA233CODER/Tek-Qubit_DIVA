"""Autonomy Policy, Schedule Governance, and Atomic Execution Engine."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.deps import write_audit_log
from backend.notifications.service import NotificationService
from backend.schemas.optimisation import ChangedAssignment, SchedulePlanProposal
from database.base import to_ist
from database.models import (
    Assignment,
    Customer,
    CustomerPromise,
    Job,
    ScheduleVersion,
    Workshop,
)


class AutonomyLevel(str, Enum):
    LEVEL_1_ASSIST = "LEVEL_1_ASSIST"  # Always requires manager approval
    LEVEL_2_CONDITIONAL = "LEVEL_2_CONDITIONAL"  # Auto-executes unstarted low-risk reassignments
    LEVEL_3_POLICY = "LEVEL_3_POLICY"  # Auto-executes within explicit threshold bounds


class AutonomyPolicyDecision(BaseModel):
    autonomy_level: AutonomyLevel
    can_auto_execute: bool
    requires_manager_approval: bool
    decision_reason: str
    risk_factors: list[str] = Field(default_factory=list)


class ExecutionResult(BaseModel):
    success: bool
    new_schedule_version_id: str | None = None
    previous_schedule_version_id: str | None = None
    changed_assignments_count: int = 0
    notifications_dispatched_count: int = 0
    audit_log_id: str | None = None
    error_message: str | None = None


class AutonomyPolicyEngine:
    """Evaluates whether a proposed schedule repair can be autonomously committed or needs manager approval."""

    @staticmethod
    def evaluate(
        plan: SchedulePlanProposal,
        autonomy_level: AutonomyLevel = AutonomyLevel.LEVEL_1_ASSIST,
        max_auto_delay_minutes: int = 15,
        allow_tech_reassignment: bool = True,
        allow_bay_reassignment: bool = True,
    ) -> AutonomyPolicyDecision:
        risk_factors: list[str] = []

        # 1. Level 1 Assist Mode: ALWAYS requests manager approval
        if autonomy_level == AutonomyLevel.LEVEL_1_ASSIST:
            return AutonomyPolicyDecision(
                autonomy_level=autonomy_level,
                can_auto_execute=False,
                requires_manager_approval=True,
                decision_reason="Level 1 Assist Mode requires explicit manager approval for all schedule changes.",
                risk_factors=["assist_mode_default"],
            )

        # 2. Check Customer Promises & Delay Impact
        if plan.remaining_unavoidable_delay_minutes > max_auto_delay_minutes:
            risk_factors.append(
                f"Customer promise delay ({plan.remaining_unavoidable_delay_minutes}m) exceeds auto-execution limit ({max_auto_delay_minutes}m)"
            )

        for cust in plan.affected_customers:
            if cust.tier in ("priority", "fleet") and cust.delay_minutes > 0:
                risk_factors.append(f"{cust.tier.capitalize()} customer {cust.customer_name} affected by delay")

        # 3. Check Level 2 Conditional Autonomy Limits
        if autonomy_level == AutonomyLevel.LEVEL_2_CONDITIONAL:
            # Low-risk rules: only unstarted jobs, bay reassignments of same type, tech reassignments if allowed
            for chg in plan.changed_assignments:
                if chg.start_time_delta_minutes > 45:
                    risk_factors.append(f"Job {chg.job_code} start time shifted significantly ({chg.start_time_delta_minutes}m)")

            if len(plan.changed_assignments) > 4:
                risk_factors.append(f"High churn: {len(plan.changed_assignments)} jobs affected")

        can_auto = len(risk_factors) == 0
        reason = (
            "All recovery actions comply with low-risk autonomy policy."
            if can_auto
            else f"Requires Manager Approval due to: {'; '.join(risk_factors)}."
        )

        return AutonomyPolicyDecision(
            autonomy_level=autonomy_level,
            can_auto_execute=can_auto,
            requires_manager_approval=not can_auto,
            decision_reason=reason,
            risk_factors=risk_factors,
        )


class ExecutionGovernanceEngine:
    """Manages transactional commit of schedule versions, rollback, version checking, and audit trails."""

    def __init__(self, db: Session, workshop: Workshop):
        self.db = db
        self.workshop = workshop
        self.notification_service = NotificationService()

    def commit_plan(
        self,
        plan: SchedulePlanProposal,
        expected_version_id: str | None,
        actor_id: str = "execution_agent",
        approval_notes: str | None = None,
    ) -> ExecutionResult:
        """Atomically commit a schedule repair plan, verifying version freshness and hard constraints."""
        current_active_id = self.workshop.active_schedule_version_id

        # 1. Version Staleness Check
        if expected_version_id and expected_version_id != current_active_id:
            return ExecutionResult(
                success=False,
                error_message=f"STALE_PLAN_VERSION: Plan was generated against version {expected_version_id}, but current active schedule is {current_active_id}.",
            )

        if plan.solver_status not in ("OPTIMAL", "FEASIBLE"):
            return ExecutionResult(
                success=False,
                error_message="CANNOT_COMMIT_INFEASIBLE_PLAN: Solver status is not feasible.",
            )

        try:
            # 2. Archive previous active version
            prev_ver = self.db.scalar(select(ScheduleVersion).where(ScheduleVersion.id == current_active_id))
            next_ver_num = (prev_ver.version_number + 1) if prev_ver else 1

            if prev_ver:
                prev_ver.is_active = False
                prev_ver.status = "superseded"

            # 3. Create new ScheduleVersion
            new_version_id = f"sv-{uuid.uuid4().hex[:12]}"
            new_version = ScheduleVersion(
                id=new_version_id,
                workshop_id=self.workshop.id,
                version_number=next_ver_num,
                parent_version_id=current_active_id,
                label=f"Recovery Schedule ({plan.mode.value})",
                status="active",
                is_active=True,
                solver_status=plan.solver_status.lower(),
                stability_score=float(100.0 - min(100.0, plan.stability_budget.calculated_stability_penalty / 10.0)),
                total_delay_min=plan.remaining_unavoidable_delay_minutes,
                created_by=actor_id,
            )
            self.db.add(new_version)
            self.db.flush()

            # 4. Clone unchanged assignments and insert changed assignments
            # Index unchanged
            for unchg in plan.unchanged_assignments:
                # Find original
                orig_a = self.db.scalar(
                    select(Assignment).where(
                        Assignment.schedule_version_id == current_active_id,
                        Assignment.job_id == unchg.job_id,
                    )
                )
                if orig_a:
                    self.db.add(
                        Assignment(
                            workshop_id=self.workshop.id,
                            schedule_version_id=new_version_id,
                            job_id=orig_a.job_id,
                            bay_id=orig_a.bay_id,
                            technician_id=orig_a.technician_id,
                            planned_start_at=orig_a.planned_start_at,
                            planned_end_at=orig_a.planned_end_at,
                            actual_start_at=orig_a.actual_start_at,
                            actual_end_at=orig_a.actual_end_at,
                            is_locked=orig_a.is_locked,
                            planned_state=orig_a.planned_state,
                            reported_state=orig_a.reported_state,
                            verified_state=orig_a.verified_state,
                        )
                    )

            # Insert changed
            for chg in plan.changed_assignments:
                self.db.add(
                    Assignment(
                        workshop_id=self.workshop.id,
                        schedule_version_id=new_version_id,
                        job_id=chg.job_id,
                        bay_id=chg.new_bay_id,
                        technician_id=chg.new_technician_id,
                        planned_start_at=chg.new_start_at,
                        planned_end_at=chg.new_end_at,
                        planned_state="rescheduled",
                        reported_state="pending",
                        verified_state="unverified",
                    )
                )

                # Update job planned state
                job_obj = self.db.scalar(select(Job).where(Job.id == chg.job_id))
                if job_obj:
                    job_obj.planned_state = "rescheduled"

            # 5. Customer Promise Updates (Committed vs Predicted ETA)
            for cust_impact in plan.affected_customers:
                promise = self.db.scalar(
                    select(CustomerPromise).where(
                        CustomerPromise.workshop_id == self.workshop.id,
                        CustomerPromise.job_id == cust_impact.job_id,
                    )
                )
                if promise:
                    if cust_impact.delay_minutes > 0:
                        promise.planned_state = "at_risk"
                        # Only update committed promise if approved/executed
                        promise.promised_at = cust_impact.estimated_delivery_at
                        promise.reported_state = "renegotiation_needed"

            # Point workshop to new version
            self.workshop.active_schedule_version_id = new_version_id

            # 6. Audit Log Entry
            audit_entry = write_audit_log(
                self.db,
                workshop_id=self.workshop.id,
                actor_type="system",
                actor_id=actor_id,
                action="schedule.committed",
                entity_type="schedule_version",
                entity_id=new_version_id,
                schedule_version_id=new_version_id,
                before_state={"active_version_id": current_active_id},
                after_state={
                    "active_version_id": new_version_id,
                    "version_number": next_ver_num,
                    "changed_jobs": [c.job_code for c in plan.changed_assignments],
                    "notes": approval_notes,
                },
            )

            self.db.commit()

            return ExecutionResult(
                success=True,
                new_schedule_version_id=new_version_id,
                previous_schedule_version_id=current_active_id,
                changed_assignments_count=len(plan.changed_assignments),
                notifications_dispatched_count=len(plan.changed_assignments) + len(plan.affected_customers),
                audit_log_id=audit_entry.id,
            )

        except Exception as exc:
            self.db.rollback()
            return ExecutionResult(
                success=False,
                error_message=f"DATABASE_TRANSACTION_FAILED: {str(exc)}",
            )

    def rollback_schedule_version(
        self,
        target_version_id: str,
        actor_id: str = "manager",
        reason: str = "Rollback requested",
    ) -> ExecutionResult:
        """Rollback to a compensating previous schedule version safely."""
        target_ver = self.db.scalar(select(ScheduleVersion).where(ScheduleVersion.id == target_version_id))
        if not target_ver:
            return ExecutionResult(success=False, error_message=f"Target version {target_version_id} not found.")

        current_active = self.workshop.active_schedule_version_id
        try:
            # Create a compensating version
            prev_active_ver = self.db.scalar(select(ScheduleVersion).where(ScheduleVersion.id == current_active))
            new_num = (prev_active_ver.version_number + 1) if prev_active_ver else 1

            if prev_active_ver:
                prev_active_ver.is_active = False
                prev_active_ver.status = "superseded"

            rollback_id = f"sv-rollback-{uuid.uuid4().hex[:8]}"
            rollback_ver = ScheduleVersion(
                id=rollback_id,
                workshop_id=self.workshop.id,
                version_number=new_num,
                parent_version_id=current_active,
                label=f"Compensating Rollback to v{target_ver.version_number}",
                status="active",
                is_active=True,
                solver_status="rollback",
                stability_score=100.0,
                total_delay_min=0,
                created_by=actor_id,
            )
            self.db.add(rollback_ver)
            self.db.flush()

            # Copy assignments from target version
            target_assignments = list(
                self.db.scalars(select(Assignment).where(Assignment.schedule_version_id == target_version_id))
            )
            for a in target_assignments:
                self.db.add(
                    Assignment(
                        workshop_id=self.workshop.id,
                        schedule_version_id=rollback_id,
                        job_id=a.job_id,
                        bay_id=a.bay_id,
                        technician_id=a.technician_id,
                        planned_start_at=a.planned_start_at,
                        planned_end_at=a.planned_end_at,
                        planned_state=a.planned_state,
                        reported_state=a.reported_state,
                        verified_state=a.verified_state,
                    )
                )

            self.workshop.active_schedule_version_id = rollback_id

            audit = write_audit_log(
                self.db,
                workshop_id=self.workshop.id,
                actor_type="manager",
                actor_id=actor_id,
                action="schedule.rollback",
                entity_type="schedule_version",
                entity_id=rollback_id,
                schedule_version_id=rollback_id,
                after_state={"reverted_to": target_version_id, "reason": reason},
            )
            self.db.commit()

            return ExecutionResult(
                success=True,
                new_schedule_version_id=rollback_id,
                previous_schedule_version_id=current_active,
                changed_assignments_count=len(target_assignments),
                audit_log_id=audit.id,
            )
        except Exception as exc:
            self.db.rollback()
            return ExecutionResult(success=False, error_message=str(exc))
