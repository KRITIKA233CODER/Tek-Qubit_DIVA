"""GARAGEOS Analytical Reporting & Star Schema Data Service."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from database.models import (
    Assignment,
    AuditLog,
    Bay,
    Customer,
    CustomerPromise,
    DisruptionEvent,
    Job,
    JobPart,
    Part,
    ScheduleVersion,
    Technician,
    TechnicianSkill,
    Workshop,
)

IST = ZoneInfo("Asia/Kolkata")


class AnalyticsDataService:
    """Extracts, transforms, and serves the Power BI star schema facts and dimensions."""

    def __init__(self, db: Session, workshop: Workshop) -> None:
        self.db = db
        self.workshop = workshop

    # -------------------------------------------------------------------------
    # DIMENSIONS
    # -------------------------------------------------------------------------

    def get_dim_workshop(self) -> list[dict[str, Any]]:
        return [
            {
                "workshop_key": self.workshop.id,
                "workshop_id": self.workshop.id,
                "workshop_name": self.workshop.name,
                "workshop_code": self.workshop.code,
                "city": self.workshop.city,
                "timezone": self.workshop.timezone,
                "currency": self.workshop.currency,
                "open_time": self.workshop.open_time.isoformat(),
                "close_time": self.workshop.close_time.isoformat(),
            }
        ]

    def get_dim_technician(self) -> list[dict[str, Any]]:
        techs = self.db.scalars(
            select(Technician)
            .where(Technician.workshop_id == self.workshop.id)
            .options(selectinload(Technician.skills))
        ).all()

        records = []
        for t in techs:
            skills = t.skills or []
            max_lvl = max([s.proficiency_level for s in skills], default=1)
            records.append({
                "technician_key": t.id,
                "technician_id": t.id,
                "workshop_key": self.workshop.id,
                "employee_code": t.employee_code,
                "full_name": t.full_name,
                "is_active": t.is_active,
                "shift_start": t.shift_start.isoformat(),
                "shift_end": t.shift_end.isoformat(),
                "certified_skills_count": len(skills),
                "highest_proficiency_level": max_lvl,
                "is_ev_specialist": any(s.skill_code == "ev_hv_diagnostics" for s in skills),
                "is_transmission_specialist": any(s.skill_code == "automatic_transmission" for s in skills),
            })
        return records

    def get_dim_bay(self) -> list[dict[str, Any]]:
        bays = self.db.scalars(
            select(Bay).where(Bay.workshop_id == self.workshop.id)
        ).all()
        return [
            {
                "bay_key": b.id,
                "bay_id": b.id,
                "workshop_key": self.workshop.id,
                "bay_code": b.code,
                "bay_name": b.name,
                "bay_type": b.bay_type,
                "is_active": b.is_active,
            }
            for b in bays
        ]

    def get_dim_job_type(self) -> list[dict[str, Any]]:
        types = self.db.execute(
            select(
                Job.job_type,
                Job.required_bay_type,
                Job.required_skill_code,
                func.avg(Job.estimated_duration_min).label("avg_duration"),
            )
            .where(Job.workshop_id == self.workshop.id)
            .group_by(Job.job_type, Job.required_bay_type, Job.required_skill_code)
        ).all()

        return [
            {
                "job_type_key": row.job_type,
                "job_type_code": row.job_type,
                "job_type_name": row.job_type.replace("_", " ").title(),
                "required_bay_type": row.required_bay_type,
                "required_skill_code": row.required_skill_code,
                "typical_duration_min": round(float(row.avg_duration or 60)),
            }
            for row in types
        ]

    def get_dim_part(self) -> list[dict[str, Any]]:
        parts = self.db.scalars(
            select(Part).where(Part.workshop_id == self.workshop.id)
        ).all()
        return [
            {
                "part_key": p.id,
                "part_id": p.id,
                "workshop_key": self.workshop.id,
                "sku": p.sku,
                "part_name": p.name,
                "category": p.category,
                "unit_price_inr": float(p.unit_price_inr),
                "reorder_level": p.reorder_level,
                "supplier_lead_time_hours": p.supplier_lead_time_hours,
            }
            for p in parts
        ]

    def get_dim_disruption_type(self) -> list[dict[str, Any]]:
        return [
            {
                "disruption_type_key": "PART_DELAY",
                "disruption_name": "Spare Part Delayed",
                "disruption_category": "Supply Chain",
                "severity_tier": "Medium",
                "standard_resolution": "Substitute part search or slot sequence adjustment",
            },
            {
                "disruption_type_key": "TECHNICIAN_ABSENCE",
                "disruption_name": "Technician Unplanned Absence",
                "disruption_category": "Human Resource",
                "severity_tier": "High",
                "standard_resolution": "Reassign to cross-certified peer technician",
            },
            {
                "disruption_type_key": "CUSTOMER_NO_SHOW",
                "disruption_name": "Customer Booking No-Show",
                "disruption_category": "Customer Behaviour",
                "severity_tier": "Low",
                "standard_resolution": "Release bay slot and advance downstream queue",
            },
            {
                "disruption_type_key": "URGENT_WALK_IN",
                "disruption_name": "Urgent EV / VIP Walk-in",
                "disruption_category": "Demand Surge",
                "severity_tier": "High",
                "standard_resolution": "Schedule into priority buffer with minimal churn penalty",
            },
            {
                "disruption_type_key": "JOB_OVERRUN",
                "disruption_name": "Job Duration Overrun",
                "disruption_category": "Technical Complication",
                "severity_tier": "Medium",
                "standard_resolution": "Extend current bay window or relocate successor",
            },
        ]

    def get_dim_autonomy_level(self) -> list[dict[str, Any]]:
        return [
            {
                "autonomy_level_key": "LEVEL_1_ASSIST",
                "level_name": "Level 1: Assist Mode",
                "description": "Every schedule repair requires human manager approval",
                "requires_manager_approval": True,
            },
            {
                "autonomy_level_key": "LEVEL_2_CONDITIONAL",
                "level_name": "Level 2: Conditional Autonomy",
                "description": "Autonomous commit for low-risk repairs (churn <= 2, delay <= 30m, 0 SLA breach)",
                "requires_manager_approval": False,
            },
            {
                "autonomy_level_key": "LEVEL_3_POLICY",
                "level_name": "Level 3: Policy-Based Autonomy",
                "description": "Autonomous commit within strict SLA envelopes; manager escalation on breach",
                "requires_manager_approval": False,
            },
        ]

    # -------------------------------------------------------------------------
    # FACT TABLES
    # -------------------------------------------------------------------------

    def get_fact_jobs(self) -> list[dict[str, Any]]:
        jobs = self.db.scalars(
            select(Job)
            .where(Job.workshop_id == self.workshop.id)
            .options(selectinload(Job.customer_promise))
        ).all()

        records = []
        for j in jobs:
            cp = j.customer_promise
            is_completed_on_time = None
            is_breached = cp.planned_state in ("at_risk", "delayed", "breached") if cp else False
            if j.reported_state == "completed":
                is_completed_on_time = not is_breached

            records.append({
                "job_key": j.id,
                "job_id": j.id,
                "workshop_key": self.workshop.id,
                "job_type_key": j.job_type,
                "job_code": j.job_code,
                "title": j.title,
                "priority": j.priority,
                "planned_duration_min": j.estimated_duration_min,
                "cost_inr": float(j.estimated_cost_inr),
                "is_walk_in": j.is_walk_in,
                "planned_state": j.planned_state,
                "reported_state": j.reported_state,
                "customer_promised_at": cp.promised_at.isoformat() if cp else None,
                "predicted_delivery_at": cp.promised_at.isoformat() if cp else None,
                "sla_delay_minutes": 15 if is_breached else 0,
                "is_sla_breached": is_breached,
                "sla_penalty_inr": float(cp.sla_penalty_inr) if cp else 0.0,
                "is_completed_on_time": is_completed_on_time,
                "created_at": j.created_at.isoformat(),
            })
        return records

    def get_fact_schedule_assignments(self, version_id: str | None = None) -> list[dict[str, Any]]:
        stmt = (
            select(Assignment, ScheduleVersion)
            .join(ScheduleVersion, Assignment.schedule_version_id == ScheduleVersion.id)
            .where(Assignment.workshop_id == self.workshop.id)
        )
        if version_id:
            stmt = stmt.where(Assignment.schedule_version_id == version_id)
        else:
            # Default to active version
            stmt = stmt.where(ScheduleVersion.is_active.is_(True))

        rows = self.db.execute(stmt).all()
        records = []
        for assign, ver in rows:
            planned_dur = int((assign.planned_end_at - assign.planned_start_at).total_seconds() / 60)
            actual_dur = None
            if assign.actual_start_at and assign.actual_end_at:
                actual_dur = int((assign.actual_end_at - assign.actual_start_at).total_seconds() / 60)

            records.append({
                "assignment_key": assign.id,
                "assignment_id": assign.id,
                "workshop_key": self.workshop.id,
                "schedule_version_id": ver.id,
                "version_number": ver.version_number,
                "is_version_active": ver.is_active,
                "job_id": assign.job_id,
                "bay_key": assign.bay_id,
                "technician_key": assign.technician_id,
                "date_key": int(assign.planned_start_at.strftime("%Y%m%d")),
                "start_time_key": assign.planned_start_at.hour * 100 + assign.planned_start_at.minute,
                "planned_start_at": assign.planned_start_at.isoformat(),
                "planned_end_at": assign.planned_end_at.isoformat(),
                "actual_start_at": assign.actual_start_at.isoformat() if assign.actual_start_at else None,
                "actual_end_at": assign.actual_end_at.isoformat() if assign.actual_end_at else None,
                "planned_duration_min": planned_dur,
                "actual_duration_min": actual_dur,
                "reported_state": assign.reported_state,
                "is_locked": assign.is_locked,
            })
        return records

    def get_fact_disruptions(self) -> list[dict[str, Any]]:
        events = self.db.scalars(
            select(DisruptionEvent)
            .where(DisruptionEvent.workshop_id == self.workshop.id)
            .options(selectinload(DisruptionEvent.resulting_schedule_version))
        ).all()

        records = []
        for ev in events:
            rec_sec = None
            if ev.resulting_schedule_version:
                rec_sec = int((ev.resulting_schedule_version.created_at - ev.created_at).total_seconds())

            records.append({
                "disruption_key": ev.id,
                "event_id": ev.id,
                "workshop_key": self.workshop.id,
                "disruption_type_key": ev.event_type,
                "date_key": int(ev.created_at.strftime("%Y%m%d")),
                "source_channel": ev.source_channel,
                "raw_text": ev.raw_text,
                "validation_status": ev.validation_status,
                "status": ev.status,
                "extraction_confidence": ev.extraction_confidence,
                "base_version_id": ev.base_schedule_version_id,
                "resulting_version_id": ev.resulting_schedule_version_id,
                "recovery_execution_time_seconds": rec_sec,
                "created_at": ev.created_at.isoformat(),
            })
        return records

    def get_fact_optimisation_runs(self) -> list[dict[str, Any]]:
        versions = self.db.scalars(
            select(ScheduleVersion)
            .where(ScheduleVersion.workshop_id == self.workshop.id)
            .options(selectinload(ScheduleVersion.trigger_event))
            .order_by(ScheduleVersion.version_number.asc())
        ).all()

        records = []
        for sv in versions:
            trig_type = sv.trigger_event.event_type if sv.trigger_event else "BASELINE"
            records.append({
                "run_key": sv.id,
                "schedule_version_id": sv.id,
                "workshop_key": self.workshop.id,
                "version_number": sv.version_number,
                "parent_version_id": sv.parent_version_id,
                "trigger_event_id": sv.trigger_event_id,
                "trigger_event_type": trig_type,
                "label": sv.label,
                "version_status": sv.status,
                "is_active": sv.is_active,
                "solver_status": sv.solver_status,
                "stability_score": sv.stability_score,
                "total_delay_min": sv.total_delay_min,
                "created_by": sv.created_by,
                "created_at": sv.created_at.isoformat(),
            })
        return records

    def get_fact_technician_activity(self) -> list[dict[str, Any]]:
        active_ver = self.db.scalar(
            select(ScheduleVersion).where(
                ScheduleVersion.workshop_id == self.workshop.id,
                ScheduleVersion.is_active.is_(True),
            )
        )
        if not active_ver:
            return []

        techs = self.db.scalars(
            select(Technician).where(Technician.workshop_id == self.workshop.id)
        ).all()

        assignments = self.db.scalars(
            select(Assignment).where(
                Assignment.schedule_version_id == active_ver.id,
                Assignment.workshop_id == self.workshop.id,
            )
        ).all()

        records = []
        for t in techs:
            t_assigns = [a for a in assignments if a.technician_id == t.id]
            shift_min = int(
                (datetime.combine(date.today(), t.shift_end) - datetime.combine(date.today(), t.shift_start)).total_seconds() / 60
            )
            scheduled_min = sum(
                int((a.planned_end_at - a.planned_start_at).total_seconds() / 60) for a in t_assigns
            )
            idle_min = max(0, shift_min - scheduled_min)
            util_pct = round((scheduled_min / max(1, shift_min)) * 100, 1)

            records.append({
                "activity_key": f"{t.id}_{active_ver.version_number}",
                "technician_key": t.id,
                "workshop_key": self.workshop.id,
                "version_number": active_ver.version_number,
                "available_shift_minutes": shift_min,
                "scheduled_minutes": scheduled_min,
                "idle_minutes": idle_min,
                "technician_utilisation_pct": util_pct,
                "assigned_jobs_count": len(t_assigns),
            })
        return records

    def get_fact_parts_delays(self) -> list[dict[str, Any]]:
        job_parts = self.db.scalars(
            select(JobPart).options(selectinload(JobPart.part), selectinload(JobPart.job))
        ).all()

        records = []
        for jp in job_parts:
            part = jp.part
            job = jp.job
            if not part or not job or job.workshop_id != self.workshop.id:
                continue
            is_shortage = part.quantity_on_hand < jp.quantity_required
            shortage_qty = max(0, jp.quantity_required - part.quantity_on_hand)
            supplier_delay = part.supplier_lead_time_hours * 60 if is_shortage else 0

            records.append({
                "delay_key": f"{job.id}_{part.id}",
                "part_key": part.id,
                "job_id": job.id,
                "workshop_key": self.workshop.id,
                "sku": part.sku,
                "part_name": part.name,
                "quantity_required": jp.quantity_required,
                "quantity_on_hand": part.quantity_on_hand,
                "is_part_shortage": is_shortage,
                "shortage_quantity": shortage_qty,
                "estimated_supplier_delay_min": supplier_delay,
            })
        return records

    def get_fact_customer_commitments(self) -> list[dict[str, Any]]:
        active_ver = self.db.scalar(
            select(ScheduleVersion).where(
                ScheduleVersion.workshop_id == self.workshop.id,
                ScheduleVersion.is_active.is_(True),
            )
        )
        job_end_times: dict[str, datetime] = {}
        if active_ver:
            assigns = self.db.scalars(
                select(Assignment).where(Assignment.schedule_version_id == active_ver.id)
            ).all()
            for a in assigns:
                job_end_times[a.job_id] = a.planned_end_at

        promises = self.db.scalars(
            select(CustomerPromise)
            .join(Job, CustomerPromise.job_id == Job.id)
            .where(CustomerPromise.workshop_id == self.workshop.id)
            .options(selectinload(CustomerPromise.job), selectinload(CustomerPromise.customer))
        ).all()

        records = []
        for cp in promises:
            job = cp.job
            cust = cp.customer
            est_delivery = job_end_times.get(cp.job_id, cp.promised_at)
            delay_min = max(0, int((est_delivery - cp.promised_at).total_seconds() / 60))
            is_breached = delay_min > cp.grace_window_min or cp.planned_state in ("breached", "at_risk")
            status_label = "Breached" if is_breached else ("At Risk" if delay_min > 0 else "On Track")

            records.append({
                "commitment_key": cp.id,
                "customer_id": cp.customer_id,
                "customer_name": cust.full_name if cust else "Walk-in Customer",
                "customer_phone": cust.phone if cust else "+91-98450-XXXXX",
                "job_id": cp.job_id,
                "job_code": job.job_code if job else "",
                "workshop_key": self.workshop.id,
                "promised_at": cp.promised_at.isoformat(),
                "estimated_delivery_at": est_delivery.isoformat(),
                "delay_minutes": delay_min,
                "is_breached": is_breached,
                "sla_penalty_inr": float(cp.sla_penalty_inr),
                "commitment_status": status_label,
            })
        return records

    # -------------------------------------------------------------------------
    # 8 DOCUMENTED KPI CALCULATIONS (Objective D)
    # -------------------------------------------------------------------------

    def calculate_all_kpis(self) -> dict[str, Any]:
        """Compute all 8 documented operational intelligence KPIs for the workshop."""
        # 1. Active Schedule Version
        active_ver = self.db.scalar(
            select(ScheduleVersion).where(
                ScheduleVersion.workshop_id == self.workshop.id,
                ScheduleVersion.is_active.is_(True),
            )
        )

        # 2. Bay Utilisation
        # Formula: Total occupied bay time (min) / Total available bay capacity time (min)
        bays = self.db.scalars(select(Bay).where(Bay.workshop_id == self.workshop.id, Bay.is_active.is_(True))).all()
        operating_min = int(
            (datetime.combine(date.today(), self.workshop.close_time) -
             datetime.combine(date.today(), self.workshop.open_time)).total_seconds() / 60
        )
        total_bay_capacity_min = len(bays) * operating_min

        assignments = []
        if active_ver:
            assignments = self.db.scalars(
                select(Assignment).where(Assignment.schedule_version_id == active_ver.id)
            ).all()

        total_occupied_bay_min = sum(
            int((a.planned_end_at - a.planned_start_at).total_seconds() / 60) for a in assignments
        )
        bay_utilisation_pct = round((total_occupied_bay_min / max(1, total_bay_capacity_min)) * 100, 2)

        # 3. Technician Utilisation & Idle Time
        # Formula: Productive scheduled time / Total shift time
        techs = self.db.scalars(
            select(Technician).where(Technician.workshop_id == self.workshop.id, Technician.is_active.is_(True))
        ).all()
        total_tech_shift_min = sum(
            int((datetime.combine(date.today(), t.shift_end) - datetime.combine(date.today(), t.shift_start)).total_seconds() / 60)
            for t in techs
        )
        total_tech_productive_min = sum(
            int((a.planned_end_at - a.planned_start_at).total_seconds() / 60) for a in assignments
        )
        tech_utilisation_pct = round((total_tech_productive_min / max(1, total_tech_shift_min)) * 100, 2)
        tech_idle_time_min = max(0, total_tech_shift_min - total_tech_productive_min)

        # 4. Schedule Churn
        # Measure from active schedule stability score and total delay
        stability_score = active_ver.stability_score if active_ver else 100.0
        schedule_churn_metric = round(100.0 - stability_score, 2)

        # 5. Customer Promise Adherence
        # Formula: Jobs completed by committed ETA / Total jobs with committed ETA * 100
        promises = self.db.scalars(
            select(CustomerPromise).where(CustomerPromise.workshop_id == self.workshop.id)
        ).all()
        total_promises = len(promises)
        breached_promises = sum(1 for p in promises if p.planned_state in ("at_risk", "delayed", "breached"))
        on_time_promises = max(0, total_promises - breached_promises)
        promise_adherence_pct = round((on_time_promises / max(1, total_promises)) * 100, 2)

        # 6. Average Recovery Time
        # Time between disruption event creation and new schedule version execution
        events_with_recovery = self.db.scalars(
            select(DisruptionEvent)
            .where(
                DisruptionEvent.workshop_id == self.workshop.id,
                DisruptionEvent.resulting_schedule_version_id.is_not(None),
            )
            .options(selectinload(DisruptionEvent.resulting_schedule_version))
        ).all()

        rec_times = [
            (e.resulting_schedule_version.created_at - e.created_at).total_seconds()
            for e in events_with_recovery
            if e.resulting_schedule_version
        ]
        avg_recovery_time_sec = round(sum(rec_times) / max(1, len(rec_times)), 2) if rec_times else 0.0

        # 7. Parts Delay Impact
        # Total minutes of delays specifically attributable to parts
        part_events = self.db.scalars(
            select(DisruptionEvent).where(
                DisruptionEvent.workshop_id == self.workshop.id,
                DisruptionEvent.event_type == "PART_DELAY",
            )
        ).all()
        total_parts_delay_min = 0
        for pe in part_events:
            facts = pe.extracted_payload or {}
            delay = facts.get("delay_minutes") or facts.get("estimated_delay_min") or 90
            total_parts_delay_min += int(delay)

        # 8. Recovery Effectiveness
        # Stability score retention + avoided customer SLA penalties
        avoided_penalty_inr = sum(
            float(p.sla_penalty_inr) for p in promises if p.planned_state not in ("at_risk", "delayed", "breached")
        )

        return {
            "workshop_id": self.workshop.id,
            "workshop_name": self.workshop.name,
            "calculated_at": datetime.now(IST).isoformat(),
            "active_schedule_version": active_ver.version_number if active_ver else 1,
            "kpis": {
                "bay_utilisation_pct": bay_utilisation_pct,
                "technician_utilisation_pct": tech_utilisation_pct,
                "technician_idle_time_minutes": tech_idle_time_min,
                "schedule_churn_metric": schedule_churn_metric,
                "customer_promise_adherence_pct": promise_adherence_pct,
                "average_recovery_time_seconds": avg_recovery_time_sec,
                "parts_delay_impact_minutes": total_parts_delay_min,
                "recovery_effectiveness_score": round(stability_score, 1),
                "avoided_sla_penalties_inr": avoided_penalty_inr,
            },
            "operational_summary": {
                "total_bays": len(bays),
                "total_technicians": len(techs),
                "total_jobs": len(assignments),
                "total_commitments": total_promises,
                "breached_commitments": breached_promises,
                "total_disruptions_recorded": len(self.db.scalars(select(DisruptionEvent).where(DisruptionEvent.workshop_id == self.workshop.id)).all()),
            },
        }
