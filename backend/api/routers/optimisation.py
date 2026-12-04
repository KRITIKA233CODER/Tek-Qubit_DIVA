"""FastAPI Router for Impact Analysis, OR-Tools CP-SAT Optimisation, and Plan Comparison."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.deps import get_active_workshop, write_audit_log
from backend.impact.engine import ImpactAnalysisEngine
from backend.optimizer.scheduler import ScheduleOptimiser
from backend.schemas.optimisation import (
    ImpactReport,
    OptimisationMode,
    PlanComparisonResponse,
    RecoveryRequest,
    SchedulePlanProposal,
)
from database.models import DisruptionEvent, Workshop
from database.session import get_db

router = APIRouter(prefix="/api/v1/optimisation", tags=["optimisation"])


def _get_event_or_404(db: Session, workshop_id: str, event_id: str) -> DisruptionEvent:
    event = db.scalar(
        select(DisruptionEvent).where(
            DisruptionEvent.id == event_id,
            DisruptionEvent.workshop_id == workshop_id,
        )
    )
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DisruptionEvent '{event_id}' not found.",
        )
    return event


@router.get("/impact/{event_id}", response_model=ImpactReport)
def get_disruption_impact(
    event_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> ImpactReport:
    """Run NetworkX graph impact analysis for a validated disruption event."""
    event = _get_event_or_404(db, workshop.id, event_id)
    engine = ImpactAnalysisEngine(db=db, workshop=workshop)
    return engine.analyze_event_impact(event)


@router.post("/compare", response_model=PlanComparisonResponse)
def compare_recovery_plans(
    payload: RecoveryRequest,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> PlanComparisonResponse:
    """Generate both Standard and Stability-Aware CP-SAT schedules and compare trade-offs side by side."""
    if not payload.event_id:
        # Pick latest validated or unhandled event
        event = db.scalar(
            select(DisruptionEvent)
            .where(
                DisruptionEvent.workshop_id == workshop.id,
                DisruptionEvent.validation_status.in_(["ACCEPTED", "validated"]),
            )
            .order_by(DisruptionEvent.created_at.desc())
        )
        if not event:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No validated disruption event found in workshop history.",
            )
    else:
        event = _get_event_or_404(db, workshop.id, payload.event_id)

    # 1. Run Impact Analysis
    impact_engine = ImpactAnalysisEngine(db=db, workshop=workshop)
    impact_report = impact_engine.analyze_event_impact(event)

    # 2. Run OR-Tools CP-SAT Solver for both modes
    optimiser = ScheduleOptimiser(db=db, workshop=workshop)

    stability_override = None
    if any(
        w is not None
        for w in (
            payload.stability_technician_weight,
            payload.stability_bay_weight,
            payload.stability_minute_weight,
        )
    ):
        stability_override = {
            "technician_change_weight": payload.stability_technician_weight or 80.0,
            "bay_change_weight": payload.stability_bay_weight or 50.0,
            "start_time_movement_weight_per_min": payload.stability_minute_weight or 3.0,
        }

    plan_standard = optimiser.solve_recovery(
        event=event,
        impact_report=impact_report,
        mode=OptimisationMode.STANDARD,
        time_limit_seconds=payload.time_limit_seconds,
        expand_scope=payload.expand_scope_if_infeasible,
    )

    plan_stability = optimiser.solve_recovery(
        event=event,
        impact_report=impact_report,
        mode=OptimisationMode.STABILITY_AWARE,
        time_limit_seconds=payload.time_limit_seconds,
        expand_scope=payload.expand_scope_if_infeasible,
        stability_override=stability_override,
    )

    # 3. Transparent trade-off comparison
    std_churn = plan_standard.stability_budget.total_technician_changes + plan_standard.stability_budget.total_bay_changes
    stab_churn = plan_stability.stability_budget.total_technician_changes + plan_stability.stability_budget.total_bay_changes
    std_delay = plan_standard.remaining_unavoidable_delay_minutes
    stab_delay = plan_stability.remaining_unavoidable_delay_minutes

    recommended = "STABILITY_AWARE" if stab_churn <= std_churn and stab_delay <= std_delay + 15 else "STANDARD"

    summary = (
        f"Standard Mode resulted in {len(plan_standard.changed_assignments)} changes "
        f"with {std_delay}m delay (Objective: {plan_standard.objective_score}). "
        f"Stability-Aware Mode preserved {len(plan_stability.unchanged_assignments)} jobs with {stab_churn} resource shifts "
        f"and {stab_delay}m delay (Objective: {plan_stability.objective_score})."
    )

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="solver",
        actor_id="cp_sat_worker",
        action="schedule.optimised",
        entity_type="disruption_event",
        entity_id=event.id,
        schedule_version_id=workshop.active_schedule_version_id,
        after_state={
            "standard_score": plan_standard.objective_score,
            "stability_score": plan_stability.objective_score,
            "recommended": recommended,
        },
    )
    db.commit()

    return PlanComparisonResponse(
        event_id=event.id,
        impact_report=impact_report,
        plans={
            "STANDARD": plan_standard,
            "STABILITY_AWARE": plan_stability,
        },
        recommended_plan=recommended,
        comparison_summary=summary,
    )
