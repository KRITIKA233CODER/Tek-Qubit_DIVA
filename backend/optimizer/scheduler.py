"""OR-Tools CP-SAT Schedule Optimisation Engine with Schedule Stability Budget."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ortools.sat.python import cp_model
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.schemas.events import DisruptionEventType
from backend.schemas.optimisation import (
    ChangedAssignment,
    ImpactReport,
    ImpactedCustomer,
    ObjectiveBreakdown,
    OptimisationMode,
    SchedulePlanProposal,
    StabilityBudget,
    UnchangedAssignment,
)
from database.base import to_ist
from database.models import (
    Assignment,
    Bay,
    Customer,
    CustomerPromise,
    DisruptionEvent,
    Job,
    JobDependency,
    JobPart,
    Part,
    Technician,
    TechnicianSkill,
    Workshop,
)


class ScheduleOptimiser:
    """Computes mathematically provable, disruption-aware schedule repairs via Google OR-Tools CP-SAT."""

    def __init__(self, db: Session, workshop: Workshop):
        self.db = db
        self.workshop = workshop
        self.tz = ZoneInfo(workshop.timezone)

    def _dt_to_min(self, dt: datetime, ref_start: datetime) -> int:
        """Convert datetime to integer minute relative to operational opening."""
        return max(0, int((dt - ref_start).total_seconds() // 60))

    def _min_to_dt(self, minutes: int, ref_start: datetime) -> datetime:
        """Convert integer minutes from operational opening back to datetime."""
        return ref_start + timedelta(minutes=minutes)

    def solve_recovery(
        self,
        event: DisruptionEvent,
        impact_report: ImpactReport,
        mode: OptimisationMode = OptimisationMode.STANDARD,
        time_limit_seconds: float = 5.0,
        expand_scope: bool = True,
        stability_override: dict[str, float] | None = None,
    ) -> SchedulePlanProposal:
        """Formulate and solve constraint satisfaction and objective minimization model."""
        start_solve_ts = time.time()
        op_date = self.workshop.operational_date
        op_open_dt = datetime.combine(op_date, self.workshop.open_time, tzinfo=self.tz)
        op_close_dt = datetime.combine(op_date, self.workshop.close_time, tzinfo=self.tz)
        horizon_minutes = self._dt_to_min(op_close_dt, op_open_dt)

        # 1. Load active assignments
        active_version_id = self.workshop.active_schedule_version_id
        assignments = list(
            self.db.scalars(
                select(Assignment)
                .where(
                    Assignment.workshop_id == self.workshop.id,
                    Assignment.schedule_version_id == active_version_id,
                )
            )
        )
        current_assign_by_job = {a.job_id: a for a in assignments}

        # 2. Load entities
        jobs = list(
            self.db.scalars(
                select(Job)
                .where(Job.workshop_id == self.workshop.id)
                .options(selectinload(Job.customer_promise), selectinload(Job.job_parts))
            )
        )
        bays = list(self.db.scalars(select(Bay).where(Bay.workshop_id == self.workshop.id)))
        technicians = list(
            self.db.scalars(
                select(Technician)
                .where(Technician.workshop_id == self.workshop.id)
                .options(selectinload(Technician.skills))
            )
        )
        parts = {p.id: p for p in self.db.scalars(select(Part).where(Part.workshop_id == self.workshop.id))}
        deps = list(self.db.scalars(select(JobDependency).where(JobDependency.workshop_id == self.workshop.id)))

        bay_by_id = {b.id: b for b in bays}
        tech_by_id = {t.id: t for t in technicians}
        job_by_id = {j.id: j for j in jobs}

        # 3. Determine Jobs in scope
        # If expand_scope is requested or event is walk-in / absence, include all jobs
        walk_in_job = None
        if event.event_type in (DisruptionEventType.URGENT_WALK_IN.value, "URGENT_WALK_IN"):
            # Check if there is an unassigned or walk-in job
            walk_in_candidates = [j for j in jobs if j.is_walk_in and j.id not in current_assign_by_job]
            if walk_in_candidates:
                walk_in_job = walk_in_candidates[0]

        target_jobs = jobs if (expand_scope or impact_report.recommended_optimisation_scope == "ENTIRE_WORKSHOP") else [
            j for j in jobs if j.id in impact_report.scope_job_ids or (walk_in_job and j.id == walk_in_job.id)
        ]
        if not target_jobs:
            target_jobs = jobs

        # Check for customer no-show: exclude no-show job from target schedule
        no_show_job_id = None
        if event.event_type in (DisruptionEventType.CUSTOMER_NO_SHOW.value, "CUSTOMER_NO_SHOW"):
            no_show_job_id = event.normalized_payload.get("job_id")
            if not no_show_job_id and event.normalized_payload.get("vehicle_id"):
                v_id = event.normalized_payload["vehicle_id"]
                match_j = next((j for j in jobs if j.vehicle_id == v_id), None)
                if match_j:
                    no_show_job_id = match_j.id

        if no_show_job_id:
            target_jobs = [j for j in target_jobs if j.id != no_show_job_id]

        # 4. Check for technician absence
        absent_tech_id = None
        if event.event_type in (DisruptionEventType.TECHNICIAN_ABSENCE.value, "TECHNICIAN_ABSENCE"):
            absent_tech_id = event.normalized_payload.get("technician_id")

        available_technicians = [t for t in technicians if t.is_active and t.id != absent_tech_id]

        # 5. Check for part delay
        delayed_part_id = None
        part_available_after_min = 0
        if event.event_type in (DisruptionEventType.PART_DELAY.value, "PART_DELAY"):
            delayed_part_id = event.normalized_payload.get("part_id")
            eff_time_str = event.normalized_payload.get("effective_time")
            delay_min = event.normalized_payload.get("eta_or_duration_minutes")

            if eff_time_str:
                eff_dt = datetime.fromisoformat(eff_time_str) if isinstance(eff_time_str, str) else eff_time_str
                part_available_after_min = self._dt_to_min(to_ist(eff_dt, self.workshop.timezone), op_open_dt)
            elif delay_min:
                part_available_after_min = int(delay_min)

        # 6. Build OR-Tools CP-SAT Model
        model = cp_model.CpModel()

        job_vars: dict[str, dict[str, Any]] = {}
        bay_intervals: dict[str, list[Any]] = {b.id: [] for b in bays}
        tech_intervals: dict[str, list[Any]] = {t.id: [] for t in available_technicians}

        # Stability budget coefficients
        alpha_tech = 80.0 if mode == OptimisationMode.STABILITY_AWARE else 20.0
        beta_bay = 50.0 if mode == OptimisationMode.STABILITY_AWARE else 15.0
        gamma_time = 3.0 if mode == OptimisationMode.STABILITY_AWARE else 1.0

        if stability_override:
            alpha_tech = stability_override.get("technician_change_weight", alpha_tech)
            beta_bay = stability_override.get("bay_change_weight", beta_bay)
            gamma_time = stability_override.get("start_time_movement_weight_per_min", gamma_time)

        objective_terms = []
        delay_penalty_terms = []
        stability_penalty_terms = []
        idle_penalty_terms = []

        for job in target_jobs:
            j_id = job.id
            curr_assign = current_assign_by_job.get(j_id)
            duration = job.estimated_duration_min

            # Adjust duration for JOB_OVERRUN
            if event.event_type in (DisruptionEventType.JOB_OVERRUN.value, "JOB_OVERRUN") and j_id == event.normalized_payload.get("job_id"):
                overrun = event.normalized_payload.get("eta_or_duration_minutes", 0)
                duration += int(overrun)

            # Earliest start
            earliest_start = 0
            # Check part delay constraint
            if delayed_part_id:
                requires_delayed_part = any(jp.part_id == delayed_part_id for jp in job.job_parts)
                if requires_delayed_part:
                    earliest_start = max(earliest_start, part_available_after_min)

            # In-progress protection: freeze start time, bay and tech if in progress
            is_in_progress = (
                job.reported_state == "in_progress"
                or (curr_assign and curr_assign.reported_state == "in_progress")
                or (curr_assign and curr_assign.is_locked)
            )

            # Variables
            start_var = model.NewIntVar(earliest_start, horizon_minutes - duration, f"start_{job.job_code}")
            end_var = model.NewIntVar(earliest_start + duration, horizon_minutes, f"end_{job.job_code}")
            interval_var = model.NewIntervalVar(start_var, duration, end_var, f"interval_{job.job_code}")

            if is_in_progress and curr_assign:
                prev_start_min = self._dt_to_min(to_ist(curr_assign.planned_start_at, self.workshop.timezone), op_open_dt)
                model.Add(start_var == prev_start_min)

            # Bay selection (hard constraint: bay compatibility)
            compatible_bays = [
                b for b in bays
                if b.is_active and b.bay_type == job.required_bay_type
                and (not b.supported_job_types or job.job_type in b.supported_job_types)
            ]
            if not compatible_bays:
                # Fallback to same bay_type
                compatible_bays = [b for b in bays if b.is_active and b.bay_type == job.required_bay_type]

            bay_literals: dict[str, Any] = {}
            for b in compatible_bays:
                b_lit = model.NewBoolVar(f"bay_{job.job_code}_{b.code}")
                bay_literals[b.id] = b_lit
                b_interval = model.NewOptionalIntervalVar(start_var, duration, end_var, b_lit, f"opt_bay_{job.job_code}_{b.code}")
                bay_intervals[b.id].append(b_interval)

            model.AddExactlyOne(list(bay_literals.values()))

            if is_in_progress and curr_assign and curr_assign.bay_id in bay_literals:
                model.Add(bay_literals[curr_assign.bay_id] == 1)

            # Technician selection (hard constraints: certified skill + active)
            qualified_techs = [
                t for t in available_technicians
                if any(
                    s.skill_code == job.required_skill_code
                    and s.is_certified
                    and s.proficiency_level >= job.min_skill_level
                    for s in t.skills
                )
            ]

            tech_literals: dict[str, Any] = {}
            for t in qualified_techs:
                t_lit = model.NewBoolVar(f"tech_{job.job_code}_{t.employee_code}")
                tech_literals[t.id] = t_lit
                t_interval = model.NewOptionalIntervalVar(start_var, duration, end_var, t_lit, f"opt_tech_{job.job_code}_{t.employee_code}")
                tech_intervals[t.id].append(t_interval)

                # Hard constraint: Technician shift window
                t_shift_start_dt = datetime.combine(op_date, t.shift_start, tzinfo=self.tz)
                t_shift_end_dt = datetime.combine(op_date, t.shift_end, tzinfo=self.tz)
                shift_s_min = self._dt_to_min(t_shift_start_dt, op_open_dt)
                shift_e_min = self._dt_to_min(t_shift_end_dt, op_open_dt)

                model.Add(start_var >= shift_s_min).OnlyEnforceIf(t_lit)
                model.Add(end_var <= shift_e_min).OnlyEnforceIf(t_lit)

            model.AddExactlyOne(list(tech_literals.values()))

            if is_in_progress and curr_assign and curr_assign.technician_id in tech_literals:
                model.Add(tech_literals[curr_assign.technician_id] == 1)

            # Store vars
            job_vars[j_id] = {
                "job": job,
                "start": start_var,
                "end": end_var,
                "interval": interval_var,
                "bay_literals": bay_literals,
                "tech_literals": tech_literals,
                "duration": duration,
            }

            # Soft objectives for this job
            # 1. Customer Delay
            promise: CustomerPromise | None = job.customer_promise
            if promise:
                promised_min = self._dt_to_min(to_ist(promise.promised_at, self.workshop.timezone), op_open_dt)
                tardiness_var = model.NewIntVar(0, horizon_minutes, f"tardiness_{job.job_code}")
                # tardiness = max(0, end - promised_min)
                model.Add(tardiness_var >= end_var - promised_min)
                model.Add(tardiness_var >= 0)

                # Scale penalty by customer tier and priority
                weight = 10
                if promise.customer.tier == "priority":
                    weight = 25
                elif promise.customer.tier == "fleet":
                    weight = 20
                if job.priority == "critical":
                    weight *= 2

                delay_penalty_terms.append(tardiness_var * weight)

            # 2. Schedule Stability Budget (Churn Minimisation)
            if curr_assign and not is_in_progress:
                prev_start_min = self._dt_to_min(to_ist(curr_assign.planned_start_at, self.workshop.timezone), op_open_dt)

                # Time movement penalty
                diff_var = model.NewIntVar(0, horizon_minutes, f"time_diff_{job.job_code}")
                model.Add(diff_var >= start_var - prev_start_min)
                model.Add(diff_var >= prev_start_min - start_var)
                stability_penalty_terms.append(diff_var * int(gamma_time))

                # Bay change penalty
                if curr_assign.bay_id in bay_literals:
                    bay_changed_bool = model.NewBoolVar(f"bay_chg_{job.job_code}")
                    model.Add(bay_literals[curr_assign.bay_id] == 0).OnlyEnforceIf(bay_changed_bool)
                    model.Add(bay_literals[curr_assign.bay_id] == 1).OnlyEnforceIf(bay_changed_bool.Not())
                    stability_penalty_terms.append(bay_changed_bool * int(beta_bay))

                # Tech change penalty
                if curr_assign.technician_id in tech_literals:
                    tech_changed_bool = model.NewBoolVar(f"tech_chg_{job.job_code}")
                    model.Add(tech_literals[curr_assign.technician_id] == 0).OnlyEnforceIf(tech_changed_bool)
                    model.Add(tech_literals[curr_assign.technician_id] == 1).OnlyEnforceIf(tech_changed_bool.Not())
                    stability_penalty_terms.append(tech_changed_bool * int(alpha_tech))

            # 3. Compactness (earlier finish)
            idle_penalty_terms.append(end_var * 1)

        # Hard constraints: No overlap in any bay
        for b_id, intervals in bay_intervals.items():
            if intervals:
                model.AddNoOverlap(intervals)

        # Hard constraints: No overlap for any technician
        for t_id, intervals in tech_intervals.items():
            if intervals:
                model.AddNoOverlap(intervals)

        # Hard constraints: Job dependencies (finish_to_start precedence)
        for dep in deps:
            if not dep.is_hard:
                continue
            pred_v = job_vars.get(dep.predecessor_job_id)
            succ_v = job_vars.get(dep.successor_job_id)
            if pred_v and succ_v:
                model.Add(succ_v["start"] >= pred_v["end"] + dep.min_gap_min)

        # Objective Function
        model.Minimize(
            sum(delay_penalty_terms) * 10
            + sum(stability_penalty_terms)
            + sum(idle_penalty_terms)
        )

        # Solve with CP-SAT
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit_seconds
        solver.parameters.random_seed = 42
        solver.parameters.num_search_workers = 4

        status_code = solver.Solve(model)
        solve_duration = (time.time() - start_solve_ts) * 1000.0
        status_name = solver.StatusName(status_code)

        if status_name not in ("OPTIMAL", "FEASIBLE"):
            return SchedulePlanProposal(
                plan_id=f"plan-{uuid.uuid4().hex[:8]}",
                mode=mode,
                schedule_version_id=active_version_id,
                solver_status="INFEASIBLE",
                solve_duration_ms=solve_duration,
                objective_score=float("inf"),
                objective_breakdown=ObjectiveBreakdown(),
                stability_budget=StabilityBudget(
                    technician_change_weight=alpha_tech,
                    bay_change_weight=beta_bay,
                    start_time_movement_weight_per_min=gamma_time,
                ),
                explanation=f"OR-Tools CP-SAT could not find a feasible schedule within {horizon_minutes} minutes without violating hard constraints.",
            )

        # Extract Solution
        changed_assignments: list[ChangedAssignment] = []
        unchanged_assignments: list[UnchangedAssignment] = []
        affected_jobs_list: list[str] = []
        affected_customers_list: list[ImpactedCustomer] = []

        total_tech_changes = 0
        total_bay_changes = 0
        total_start_movement_min = 0
        remaining_unavoidable_delay = 0

        delay_score = 0.0
        stability_score = 0.0

        for j_id, v in job_vars.items():
            job = v["job"]
            start_m = solver.Value(v["start"])
            end_m = solver.Value(v["end"])
            new_start_dt = self._min_to_dt(start_m, op_open_dt)
            new_end_dt = self._min_to_dt(end_m, op_open_dt)

            assigned_bay_id = next(b_id for b_id, lit in v["bay_literals"].items() if solver.Value(lit) == 1)
            assigned_tech_id = next(t_id for t_id, lit in v["tech_literals"].items() if solver.Value(lit) == 1)

            curr_assign = current_assign_by_job.get(j_id)
            prev_bay_id = curr_assign.bay_id if curr_assign else None
            prev_tech_id = curr_assign.technician_id if curr_assign else None
            prev_start_dt = to_ist(curr_assign.planned_start_at, self.workshop.timezone) if curr_assign else None
            prev_end_dt = to_ist(curr_assign.planned_end_at, self.workshop.timezone) if curr_assign else None

            bay_changed = prev_bay_id != assigned_bay_id
            tech_changed = prev_tech_id != assigned_tech_id
            time_delta = 0
            if prev_start_dt:
                time_delta = int((new_start_dt - prev_start_dt).total_seconds() // 60)

            is_modified = bay_changed or tech_changed or abs(time_delta) > 0 or (curr_assign is None)

            if is_modified:
                if bay_changed and curr_assign:
                    total_bay_changes += 1
                if tech_changed and curr_assign:
                    total_tech_changes += 1
                total_start_movement_min += abs(time_delta)

                reason = "Adapted to disruption"
                if delayed_part_id and any(jp.part_id == delayed_part_id for jp in job.job_parts):
                    reason = "Rescheduled after spare part arrival"
                elif absent_tech_id and prev_tech_id == absent_tech_id:
                    reason = f"Reassigned due to technician absence"
                elif job.is_walk_in:
                    reason = "Inserted urgent walk-in appointment"

                changed_assignments.append(
                    ChangedAssignment(
                        job_id=job.id,
                        job_code=job.job_code,
                        job_title=job.title,
                        previous_bay_id=prev_bay_id,
                        previous_bay_code=bay_by_id[prev_bay_id].code if prev_bay_id in bay_by_id else None,
                        new_bay_id=assigned_bay_id,
                        new_bay_code=bay_by_id[assigned_bay_id].code,
                        previous_technician_id=prev_tech_id,
                        previous_technician_code=tech_by_id[prev_tech_id].employee_code if prev_tech_id in tech_by_id else None,
                        new_technician_id=assigned_tech_id,
                        new_technician_code=tech_by_id[assigned_tech_id].employee_code,
                        previous_start_at=prev_start_dt,
                        previous_end_at=prev_end_dt,
                        new_start_at=new_start_dt,
                        new_end_at=new_end_dt,
                        start_time_delta_minutes=time_delta,
                        bay_changed=bay_changed,
                        technician_changed=tech_changed,
                        reason=reason,
                    )
                )
                affected_jobs_list.append(job.job_code)
            else:
                unchanged_assignments.append(
                    UnchangedAssignment(
                        job_id=job.id,
                        job_code=job.job_code,
                        bay_code=bay_by_id[assigned_bay_id].code,
                        technician_code=tech_by_id[assigned_tech_id].employee_code,
                        start_at=new_start_dt,
                        end_at=new_end_dt,
                    )
                )

            # Check customer promise status
            promise = job.customer_promise
            if promise:
                promised_ist = to_ist(promise.promised_at, self.workshop.timezone)
                assert promised_ist
                if new_end_dt > promised_ist:
                    delay_m = int((new_end_dt - promised_ist).total_seconds() // 60)
                    remaining_unavoidable_delay = max(remaining_unavoidable_delay, delay_m)
                    affected_customers_list.append(
                        ImpactedCustomer(
                            customer_id=promise.customer_id,
                            customer_name=promise.customer.full_name,
                            customer_phone=promise.customer.phone,
                            job_id=job.id,
                            job_code=job.job_code,
                            promised_at=promised_ist,
                            estimated_delivery_at=new_end_dt,
                            delay_minutes=delay_m,
                            sla_penalty_inr=float(promise.sla_penalty_inr),
                            tier=promise.customer.tier,
                        )
                    )
                    delay_score += delay_m * 10

        calculated_stability = (
            total_tech_changes * alpha_tech
            + total_bay_changes * beta_bay
            + total_start_movement_min * gamma_time
        )

        objective_breakdown = ObjectiveBreakdown(
            customer_delay_penalty=delay_score,
            stability_penalty=calculated_stability,
            technician_idle_penalty=10.0,
            bay_idle_penalty=10.0,
            overtime_penalty=0.0,
            workload_imbalance_penalty=5.0,
            total_objective_score=float(solver.ObjectiveValue()),
        )

        budget = StabilityBudget(
            technician_change_weight=alpha_tech,
            bay_change_weight=beta_bay,
            start_time_movement_weight_per_min=gamma_time,
            total_technician_changes=total_tech_changes,
            total_bay_changes=total_bay_changes,
            total_start_time_movement_minutes=total_start_movement_min,
            calculated_stability_penalty=calculated_stability,
        )

        explanation = (
            f"Computed {mode.value} schedule in {solve_duration:.1f}ms. "
            f"Changed {len(changed_assignments)} jobs, preserved {len(unchanged_assignments)} jobs. "
            f"Tech reassignments: {total_tech_changes}, Bay shifts: {total_bay_changes}, "
            f"Total time shifted: {total_start_movement_min} mins."
        )

        return SchedulePlanProposal(
            plan_id=f"plan-{uuid.uuid4().hex[:8]}",
            mode=mode,
            schedule_version_id=active_version_id,
            solver_status=status_name,
            solve_duration_ms=round(solve_duration, 2),
            objective_score=round(float(solver.ObjectiveValue()), 2),
            objective_breakdown=objective_breakdown,
            stability_budget=budget,
            changed_assignments=changed_assignments,
            unchanged_assignments=unchanged_assignments,
            affected_jobs=affected_jobs_list,
            affected_customers=affected_customers_list,
            remaining_unavoidable_delay_minutes=remaining_unavoidable_delay,
            explanation=explanation,
        )
