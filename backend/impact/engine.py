"""NetworkX-based deterministic impact analysis engine for GARAGEOS."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.schemas.events import DisruptionEventType
from backend.schemas.optimisation import ImpactReport, ImpactedCustomer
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
    ScheduleVersion,
    Technician,
    Workshop,
)


class ImpactAnalysisEngine:
    """Constructs a live dependency graph using NetworkX and calculates downstream disruption radius."""

    def __init__(self, db: Session, workshop: Workshop):
        self.db = db
        self.workshop = workshop
        self.tz = ZoneInfo(workshop.timezone)

    def build_workshop_graph(
        self,
        active_version_id: str | None = None,
    ) -> tuple[nx.DiGraph, dict[str, Any]]:
        """Build directed dependency multigraph from actual database relationships."""
        G = nx.DiGraph()
        lookup_data: dict[str, Any] = {}

        target_version_id = active_version_id or self.workshop.active_schedule_version_id
        if not target_version_id:
            return G, lookup_data

        # 1. Load active assignments
        assignments = list(
            self.db.scalars(
                select(Assignment)
                .where(
                    Assignment.workshop_id == self.workshop.id,
                    Assignment.schedule_version_id == target_version_id,
                )
                .order_by(Assignment.planned_start_at.asc())
            )
        )
        lookup_data["assignments"] = {a.job_id: a for a in assignments}

        # 2. Add Job nodes
        jobs = list(
            self.db.scalars(
                select(Job)
                .where(Job.workshop_id == self.workshop.id)
                .options(selectinload(Job.customer_promise), selectinload(Job.job_parts))
            )
        )
        for job in jobs:
            j_node = f"job:{job.id}"
            G.add_node(
                j_node,
                type="job",
                id=job.id,
                code=job.job_code,
                title=job.title,
                duration=job.estimated_duration_min,
                priority=job.priority,
                status=job.reported_state,
            )
            lookup_data[j_node] = job

        # 3. Add Part nodes and requirement edges (part -> job)
        parts = list(self.db.scalars(select(Part).where(Part.workshop_id == self.workshop.id)))
        for part in parts:
            p_node = f"part:{part.id}"
            G.add_node(
                p_node,
                type="part",
                id=part.id,
                sku=part.sku,
                name=part.name,
                on_hand=part.quantity_on_hand,
            )
            lookup_data[p_node] = part

        job_parts = list(
            self.db.scalars(
                select(JobPart).join(Job).where(Job.workshop_id == self.workshop.id)
            )
        )
        for jp in job_parts:
            G.add_edge(f"part:{jp.part_id}", f"job:{jp.job_id}", relation="requires_part", qty=jp.quantity_required)

        # 4. Add Precedence edges from JobDependency (pred_job -> succ_job)
        deps = list(
            self.db.scalars(
                select(JobDependency).where(JobDependency.workshop_id == self.workshop.id)
            )
        )
        for d in deps:
            G.add_edge(
                f"job:{d.predecessor_job_id}",
                f"job:{d.successor_job_id}",
                relation="precedence",
                min_gap_min=d.min_gap_min,
                is_hard=d.is_hard,
            )

        # 5. Add Resource Sequence chains in current active schedule (bay & tech temporal order)
        # Group assignments by bay and technician to model schedule cascade
        by_bay: dict[str, list[Assignment]] = {}
        by_tech: dict[str, list[Assignment]] = {}
        for a in assignments:
            by_bay.setdefault(a.bay_id, []).append(a)
            by_tech.setdefault(a.technician_id, []).append(a)

        for bay_id, b_assigns in by_bay.items():
            b_assigns.sort(key=lambda x: x.planned_start_at)
            for i in range(len(b_assigns) - 1):
                G.add_edge(
                    f"job:{b_assigns[i].job_id}",
                    f"job:{b_assigns[i+1].job_id}",
                    relation="shared_bay_sequence",
                    bay_id=bay_id,
                )

        for tech_id, t_assigns in by_tech.items():
            t_assigns.sort(key=lambda x: x.planned_start_at)
            for i in range(len(t_assigns) - 1):
                G.add_edge(
                    f"job:{t_assigns[i].job_id}",
                    f"job:{t_assigns[i+1].job_id}",
                    relation="shared_tech_sequence",
                    tech_id=tech_id,
                )

        return G, lookup_data

    def analyze_event_impact(
        self,
        event: DisruptionEvent,
    ) -> ImpactReport:
        """Trace causal ripple across NetworkX DAG and identify direct + downstream affected resources."""
        G, lookup_data = self.build_workshop_graph()
        norm = event.normalized_payload or {}
        extracted = event.extracted_payload or {}

        event_type = event.event_type
        root_cause = event.explanation_summary or f"Disruption {event_type} registered."

        directly_affected_jobs: set[str] = set()
        directly_affected_techs: set[str] = set()
        directly_affected_bays: set[str] = set()
        delayed_parts: list[str] = []

        target_part_id = norm.get("part_id")
        target_job_id = norm.get("job_id")
        target_tech_id = norm.get("technician_id")
        target_vehicle_id = norm.get("vehicle_id")

        assignments = lookup_data.get("assignments", {})

        # Identify direct root impact nodes
        if event_type == DisruptionEventType.PART_DELAY.value or event_type == "PART_DELAY":
            if target_part_id:
                p_node = f"part:{target_part_id}"
                part_obj = lookup_data.get(p_node)
                delayed_parts.append(part_obj.sku if part_obj else target_part_id)
                # Successors of part node in graph are directly affected jobs
                if p_node in G:
                    for succ in G.successors(p_node):
                        if G.nodes[succ].get("type") == "job":
                            directly_affected_jobs.add(G.nodes[succ]["id"])

        elif event_type == DisruptionEventType.TECHNICIAN_ABSENCE.value or event_type == "TECHNICIAN_ABSENCE":
            if target_tech_id:
                directly_affected_techs.add(target_tech_id)
                # All jobs currently assigned to this technician are directly affected
                for j_id, a in assignments.items():
                    if a.technician_id == target_tech_id:
                        directly_affected_jobs.add(j_id)

        elif event_type in (DisruptionEventType.CUSTOMER_NO_SHOW.value, "CUSTOMER_NO_SHOW",
                            DisruptionEventType.JOB_OVERRUN.value, "JOB_OVERRUN"):
            if target_job_id:
                directly_affected_jobs.add(target_job_id)
            elif target_vehicle_id:
                # Find job matching vehicle
                for node, data in G.nodes(data=True):
                    if data.get("type") == "job":
                        job_obj = lookup_data.get(node)
                        if job_obj and job_obj.vehicle_id == target_vehicle_id:
                            directly_affected_jobs.add(job_obj.id)

        elif event_type in (DisruptionEventType.URGENT_WALK_IN.value, "URGENT_WALK_IN"):
            # Walk-in doesn't affect existing jobs until inserted, but contends for bays/techs
            root_cause = "Urgent walk-in vehicle arrival requires immediate slot allocation."

        # Fetch direct bays and techs from directly affected jobs
        for j_id in directly_affected_jobs:
            a = assignments.get(j_id)
            if a:
                directly_affected_bays.add(a.bay_id)
                directly_affected_techs.add(a.technician_id)

        # Downstream impact calculation using NetworkX BFS/descendants
        downstream_affected_jobs: set[str] = set()
        for j_id in directly_affected_jobs:
            j_node = f"job:{j_id}"
            if j_node in G:
                descendants = nx.descendants(G, j_node)
                for desc in descendants:
                    if G.nodes[desc].get("type") == "job":
                        desc_id = G.nodes[desc]["id"]
                        if desc_id not in directly_affected_jobs:
                            downstream_affected_jobs.add(desc_id)

        # Identify impacted customers and calculate delays
        all_affected_job_ids = directly_affected_jobs | downstream_affected_jobs
        impacted_customers: list[ImpactedCustomer] = []
        capacity_loss_minutes = 0
        idle_time_increase_minutes = 0

        # Estimated delay heuristic from event
        base_delay = norm.get("eta_or_duration_minutes") or extracted.get("eta_or_duration_minutes") or 60

        for j_id in all_affected_job_ids:
            j_node = f"job:{j_id}"
            job_obj = lookup_data.get(j_node)
            if not job_obj:
                continue
            a = assignments.get(j_id)
            if a:
                capacity_loss_minutes += job_obj.estimated_duration_min
            promise: CustomerPromise | None = job_obj.customer_promise
            if promise:
                cust: Customer = promise.customer
                promised_ist = to_ist(promise.promised_at, self.workshop.timezone)
                current_planned_end = to_ist(a.planned_end_at, self.workshop.timezone) if a else promised_ist
                assert promised_ist and current_planned_end
                estimated_delivery = current_planned_end + timedelta(minutes=base_delay)
                delay_min = max(0, int((estimated_delivery - promised_ist).total_seconds() // 60))

                if delay_min > 0 or j_id in directly_affected_jobs:
                    impacted_customers.append(
                        ImpactedCustomer(
                            customer_id=cust.id,
                            customer_name=cust.full_name,
                            customer_phone=cust.phone,
                            job_id=job_obj.id,
                            job_code=job_obj.job_code,
                            promised_at=promised_ist,
                            estimated_delivery_at=estimated_delivery,
                            delay_minutes=delay_min,
                            sla_penalty_inr=float(promise.sla_penalty_inr),
                            tier=cust.tier,
                        )
                    )

        # Recommended scope
        recommended_scope = "AFFECTED_SUBGRAPH"
        if len(all_affected_job_ids) >= 5 or event_type in (
            DisruptionEventType.TECHNICIAN_ABSENCE.value, "TECHNICIAN_ABSENCE",
            DisruptionEventType.URGENT_WALK_IN.value, "URGENT_WALK_IN",
        ):
            recommended_scope = "ENTIRE_WORKSHOP"

        scope_jobs = list(all_affected_job_ids) if recommended_scope == "AFFECTED_SUBGRAPH" else [
            G.nodes[n]["id"] for n in G.nodes if G.nodes[n].get("type") == "job"
        ]

        # Bay & Tech lookup helpers
        tech_codes = [
            t.employee_code for t in self.db.scalars(
                select(Technician).where(Technician.id.in_(directly_affected_techs))
            )
        ]
        bay_codes = [
            b.code for b in self.db.scalars(
                select(Bay).where(Bay.id.in_(directly_affected_bays))
            )
        ]
        direct_job_codes = [
            j.job_code for j in self.db.scalars(
                select(Job).where(Job.id.in_(directly_affected_jobs))
            )
        ]
        downstream_job_codes = [
            j.job_code for j in self.db.scalars(
                select(Job).where(Job.id.in_(downstream_affected_jobs))
            )
        ]

        return ImpactReport(
            event_id=event.id,
            event_type=event_type,
            root_cause=root_cause,
            directly_affected_jobs=direct_job_codes,
            downstream_affected_jobs=downstream_job_codes,
            directly_affected_technicians=tech_codes,
            directly_affected_bays=bay_codes,
            delayed_or_unavailable_parts=delayed_parts,
            affected_customers=impacted_customers,
            estimated_capacity_loss_minutes=capacity_loss_minutes,
            estimated_idle_time_increase_minutes=idle_time_increase_minutes,
            recommended_optimisation_scope=recommended_scope,
            scope_job_ids=scope_jobs,
            graph_node_count=G.number_of_nodes(),
            graph_edge_count=G.number_of_edges(),
        )
