"""Deterministic hard-constraint validator for GARAGEOS schedule versions."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from database.base import to_ist
from database.models import (
    Assignment,
    Bay,
    CustomerPromise,
    Job,
    JobDependency,
    JobPart,
    Part,
    ScheduleVersion,
    Technician,
    Workshop,
)


@dataclass
class ScheduleValidationResult:
    """Result of evaluating all deterministic hard constraints on a schedule version."""

    is_valid: bool
    violations: list[str] = field(default_factory=list)
    checked_assignments: int = 0


def _overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    return a_start < b_end and b_start < a_end


def _has_cycle(edges: list[tuple[str, str]]) -> bool:
    adj: dict[str, list[str]] = defaultdict(list)
    nodes: set[str] = set()
    for u, v in edges:
        adj[u].append(v)
        nodes.add(u)
        nodes.add(v)
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

    def dfs(node: str) -> bool:
        state[node] = 1
        for nxt in adj.get(node, []):
            nxt_state = state.get(nxt, 0)
            if nxt_state == 1:
                return True
            if nxt_state == 0 and dfs(nxt):
                return True
        state[node] = 2
        return False

    return any(state.get(n, 0) == 0 and dfs(n) for n in nodes)


def validate_schedule_version(
    db: Session,
    schedule_version_id: str,
    *,
    require_all_jobs_scheduled: bool = True,
) -> ScheduleValidationResult:
    """Validate every hard constraint on a schedule version against live database state."""
    violations: list[str] = []

    version = db.scalar(
        select(ScheduleVersion).where(ScheduleVersion.id == schedule_version_id)
    )
    if version is None:
        return ScheduleValidationResult(
            is_valid=False,
            violations=[f"ScheduleVersion {schedule_version_id} not found."],
        )

    workshop = db.scalar(select(Workshop).where(Workshop.id == version.workshop_id))
    if workshop is None:
        return ScheduleValidationResult(
            is_valid=False,
            violations=[f"Workshop {version.workshop_id} not found."],
        )

    tz = ZoneInfo(workshop.timezone)
    op_open = datetime.combine(workshop.operational_date, workshop.open_time, tzinfo=tz)
    op_close = datetime.combine(workshop.operational_date, workshop.close_time, tzinfo=tz)

    assignments = list(
        db.scalars(
            select(Assignment)
            .where(Assignment.schedule_version_id == schedule_version_id)
            .order_by(Assignment.planned_start_at)
        )
    )

    jobs = {
        j.id: j
        for j in db.scalars(
            select(Job)
            .where(Job.workshop_id == workshop.id)
            .options(selectinload(Job.job_parts), selectinload(Job.customer_promise))
        )
    }
    bays = {
        b.id: b
        for b in db.scalars(select(Bay).where(Bay.workshop_id == workshop.id))
    }
    technicians = {
        t.id: t
        for t in db.scalars(
            select(Technician)
            .where(Technician.workshop_id == workshop.id)
            .options(selectinload(Technician.skills))
        )
    }
    parts = {
        p.id: p
        for p in db.scalars(select(Part).where(Part.workshop_id == workshop.id))
    }
    dependencies = list(
        db.scalars(
            select(JobDependency).where(JobDependency.workshop_id == workshop.id)
        )
    )

    by_job: dict[str, Assignment] = {}
    by_bay: dict[str, list[Assignment]] = defaultdict(list)
    by_tech: dict[str, list[Assignment]] = defaultdict(list)
    part_usage: dict[str, int] = defaultdict(int)

    for a in assignments:
        if a.schedule_version_id != schedule_version_id:
            violations.append(f"Assignment {a.id} belongs to unexpected version.")
        job = jobs.get(a.job_id)
        bay = bays.get(a.bay_id)
        tech = technicians.get(a.technician_id)
        if job is None or bay is None or tech is None:
            violations.append(f"Assignment {a.id} references missing job/bay/technician.")
            continue

        if a.job_id in by_job:
            violations.append(f"Job {job.job_code} assigned multiple times in version.")
        by_job[a.job_id] = a
        by_bay[a.bay_id].append(a)
        by_tech[a.technician_id].append(a)

        start_ist = to_ist(a.planned_start_at, workshop.timezone)
        end_ist = to_ist(a.planned_end_at, workshop.timezone)
        assert start_ist is not None and end_ist is not None

        duration_min = int((end_ist - start_ist).total_seconds() // 60)
        if duration_min < job.estimated_duration_min:
            violations.append(
                f"{job.job_code}: assigned duration {duration_min}m < estimated {job.estimated_duration_min}m."
            )

        # Workshop hours check
        if start_ist < op_open or end_ist > op_close:
            violations.append(
                f"{job.job_code}: window {start_ist.strftime('%H:%M')}-{end_ist.strftime('%H:%M')} "
                f"outside workshop hours {workshop.open_time}-{workshop.close_time}."
            )

        # Bay compatibility check
        if not bay.is_active:
            violations.append(f"{job.job_code}: assigned to inactive bay {bay.code}.")
        if bay.bay_type != job.required_bay_type:
            violations.append(
                f"{job.job_code}: bay {bay.code} type '{bay.bay_type}' != required '{job.required_bay_type}'."
            )
        if bay.supported_job_types and job.job_type not in bay.supported_job_types:
            violations.append(
                f"{job.job_code}: job_type '{job.job_type}' not supported by bay {bay.code}."
            )

        # Technician qualification and shift check
        if not tech.is_active:
            violations.append(f"{job.job_code}: assigned to inactive technician {tech.employee_code}.")
        matching_skills = [
            s
            for s in tech.skills
            if s.skill_code == job.required_skill_code
            and s.is_certified
            and s.proficiency_level >= job.min_skill_level
        ]
        if not matching_skills:
            violations.append(
                f"{job.job_code}: technician {tech.employee_code} lacks certified skill "
                f"'{job.required_skill_code}' >= L{job.min_skill_level}."
            )

        shift_start = datetime.combine(start_ist.date(), tech.shift_start, tzinfo=tz)
        shift_end = datetime.combine(start_ist.date(), tech.shift_end, tzinfo=tz)
        if start_ist < shift_start or end_ist > shift_end:
            violations.append(
                f"{job.job_code}: window {start_ist.strftime('%H:%M')}-{end_ist.strftime('%H:%M')} "
                f"exceeds {tech.employee_code} shift {tech.shift_start}-{tech.shift_end}."
            )

        # Customer promise feasibility check
        promise: CustomerPromise | None = job.customer_promise
        if promise is not None:
            promised_ist = to_ist(promise.promised_at, workshop.timezone)
            assert promised_ist is not None
            if end_ist > promised_ist:
                violations.append(
                    f"{job.job_code}: planned_end {end_ist.strftime('%H:%M')} exceeds promised "
                    f"{promised_ist.strftime('%H:%M')}."
                )

        # Part availability & arrival check
        for jp in job.job_parts:
            part = parts.get(jp.part_id)
            if part is None:
                violations.append(f"{job.job_code}: references missing part {jp.part_id}.")
                continue
            part_usage[part.id] += jp.quantity_required
            if part.expected_arrival_at is not None:
                eta_ist = to_ist(part.expected_arrival_at, workshop.timezone)
                assert eta_ist is not None
                if start_ist < eta_ist:
                    violations.append(
                        f"{job.job_code}: starts before part {part.sku} ETA {eta_ist.strftime('%H:%M')}."
                    )

    if require_all_jobs_scheduled:
        for job_id, job in jobs.items():
            if job.planned_state != "cancelled" and job_id not in by_job:
                violations.append(f"Job {job.job_code} is not scheduled in version {version.version_number}.")

    # No bay double-booking
    for bay_id, bay_assignments in by_bay.items():
        bay_code = bays[bay_id].code
        for i in range(len(bay_assignments)):
            for k in range(i + 1, len(bay_assignments)):
                a1, a2 = bay_assignments[i], bay_assignments[k]
                s1, e1 = to_ist(a1.planned_start_at, workshop.timezone), to_ist(a1.planned_end_at, workshop.timezone)
                s2, e2 = to_ist(a2.planned_start_at, workshop.timezone), to_ist(a2.planned_end_at, workshop.timezone)
                assert s1 and e1 and s2 and e2
                if _overlaps(s1, e1, s2, e2):
                    violations.append(
                        f"Bay {bay_code} double-booked between {jobs[a1.job_id].job_code} and {jobs[a2.job_id].job_code}."
                    )

    # No technician double-booking
    for tech_id, tech_assignments in by_tech.items():
        emp_code = technicians[tech_id].employee_code
        for i in range(len(tech_assignments)):
            for k in range(i + 1, len(tech_assignments)):
                a1, a2 = tech_assignments[i], tech_assignments[k]
                s1, e1 = to_ist(a1.planned_start_at, workshop.timezone), to_ist(a1.planned_end_at, workshop.timezone)
                s2, e2 = to_ist(a2.planned_start_at, workshop.timezone), to_ist(a2.planned_end_at, workshop.timezone)
                assert s1 and e1 and s2 and e2
                if _overlaps(s1, e1, s2, e2):
                    violations.append(
                        f"Technician {emp_code} double-booked between {jobs[a1.job_id].job_code} and {jobs[a2.job_id].job_code}."
                    )

    # DAG cycle and precedence check
    if _has_cycle([(d.predecessor_job_id, d.successor_job_id) for d in dependencies]):
        violations.append("Job dependency graph contains a cycle.")

    for dep in dependencies:
        if not dep.is_hard:
            continue
        pred_a = by_job.get(dep.predecessor_job_id)
        succ_a = by_job.get(dep.successor_job_id)
        if pred_a is None or succ_a is None:
            continue
        pred_end = to_ist(pred_a.planned_end_at, workshop.timezone)
        succ_start = to_ist(succ_a.planned_start_at, workshop.timezone)
        assert pred_end and succ_start
        required_start = pred_end + timedelta(minutes=dep.min_gap_min)
        if succ_start < required_start:
            violations.append(
                f"Dependency {jobs[dep.predecessor_job_id].job_code} -> {jobs[dep.successor_job_id].job_code} "
                f"violated (succ starts {succ_start.strftime('%H:%M')} < {required_start.strftime('%H:%M')})."
            )

    # Aggregate part stock check
    for part_id, used_qty in part_usage.items():
        part = parts[part_id]
        if used_qty > part.quantity_on_hand:
            violations.append(
                f"Part {part.sku} over-allocated: required {used_qty} > on_hand {part.quantity_on_hand}."
            )

    return ScheduleValidationResult(
        is_valid=len(violations) == 0,
        violations=violations,
        checked_assignments=len(assignments),
    )
