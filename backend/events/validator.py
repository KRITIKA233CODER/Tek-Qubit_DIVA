"""Deterministic validation service resolving raw/extracted event entities against the database."""

from __future__ import annotations

import hashlib
from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.config import get_settings
from backend.schemas.events import (
    DeterministicValidationResult,
    DisruptionEventType,
    ExtractedEventPayload,
    ResolvedEntities,
    ValidationCandidate,
    ValidationIssue,
    ValidationOutcome,
)
from database.base import to_ist
from database.models import (
    Assignment,
    Customer,
    DisruptionEvent,
    Job,
    JobPart,
    Part,
    Technician,
    Vehicle,
    Workshop,
)


def compute_event_fingerprint(
    workshop_id: str,
    event_type: str,
    vehicle_reg: str | None,
    job_code: str | None,
    part_sku: str | None,
    tech_code: str | None,
    effective_time_str: str | None,
) -> str:
    """Create a deterministic hash string to identify duplicate physical disruption reports."""
    key = f"{workshop_id}|{event_type}|{vehicle_reg or ''}|{job_code or ''}|{part_sku or ''}|{tech_code or ''}|{effective_time_str or ''}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


class DeterministicEventValidator:
    """Validates extracted event payloads against workshop database truth.

    Guarantees:
    - Does NOT trust LLM confidence as truth.
    - Resolves exact database entities or identifies ambiguities/collisions.
    - Validates impossible timestamps and operational window constraints.
    - Flags duplicates or missing references.
    """

    def __init__(self, db: Session, workshop: Workshop):
        self.db = db
        self.workshop = workshop
        self.tz = ZoneInfo(workshop.timezone)

    def validate(
        self,
        extracted: ExtractedEventPayload,
        raw_text: str,
        current_event_id: str | None = None,
        override_entities: dict[str, Any] | None = None,
    ) -> DeterministicValidationResult:
        overrides = override_entities or {}
        issues: list[ValidationIssue] = []
        checks_run: list[str] = []

        resolved = ResolvedEntities(
            workshop_id=self.workshop.id,
            workshop_code=self.workshop.code,
        )

        entities = extracted.affected_entities
        raw_reg = overrides.get("vehicle_registration") or entities.vehicle_registration
        raw_job = overrides.get("job_code") or entities.job_code
        raw_tech = overrides.get("technician_name_or_code") or entities.technician_name_or_code
        raw_part = overrides.get("part_sku_or_name") or entities.part_sku_or_name

        # 1. Resolve Vehicle
        checks_run.append("resolve_vehicle")
        if raw_reg:
            norm_reg = raw_reg.replace(" ", "").replace("-", "").upper()
            matching_vehicles = list(
                self.db.scalars(
                    select(Vehicle).where(
                        Vehicle.workshop_id == self.workshop.id,
                        func.replace(func.replace(func.upper(Vehicle.registration_number), "-", ""), " ", "")
                        == norm_reg,
                    )
                )
            )
            if len(matching_vehicles) == 1:
                resolved.vehicle_id = matching_vehicles[0].id
                resolved.vehicle_registration = matching_vehicles[0].registration_number
                resolved.customer_id = matching_vehicles[0].customer_id
            elif len(matching_vehicles) > 1:
                issues.append(
                    ValidationIssue(
                        code="AMBIGUOUS_VEHICLE",
                        field="vehicle_registration",
                        message=f"Ambiguous vehicle registration '{raw_reg}' matches multiple records.",
                        candidates=[
                            ValidationCandidate(
                                entity_type="vehicle",
                                entity_id=v.id,
                                label=f"{v.registration_number} ({v.make} {v.model})",
                            )
                            for v in matching_vehicles
                        ],
                    )
                )
            else:
                issues.append(
                    ValidationIssue(
                        code="UNKNOWN_VEHICLE",
                        field="vehicle_registration",
                        message=f"Vehicle registration '{raw_reg}' not found in workshop registry.",
                    )
                )

        # 2. Resolve Job
        checks_run.append("resolve_job")
        if raw_job:
            job = self.db.scalar(
                select(Job).where(
                    Job.workshop_id == self.workshop.id,
                    Job.job_code == raw_job.upper(),
                )
            )
            if job:
                resolved.job_id = job.id
                resolved.job_code = job.job_code
                if not resolved.vehicle_id:
                    resolved.vehicle_id = job.vehicle_id
            else:
                issues.append(
                    ValidationIssue(
                        code="UNKNOWN_JOB",
                        field="job_code",
                        message=f"Job code '{raw_job}' not found in workshop jobs.",
                    )
                )
        elif resolved.vehicle_id and not raw_job:
            # If vehicle is known, see if there is an active job for it today
            jobs_for_vehicle = list(
                self.db.scalars(
                    select(Job).where(
                        Job.workshop_id == self.workshop.id,
                        Job.vehicle_id == resolved.vehicle_id,
                        Job.planned_state != "cancelled",
                    )
                )
            )
            if len(jobs_for_vehicle) == 1:
                resolved.job_id = jobs_for_vehicle[0].id
                resolved.job_code = jobs_for_vehicle[0].job_code
            elif len(jobs_for_vehicle) > 1 and extracted.event_type != DisruptionEventType.URGENT_WALK_IN:
                issues.append(
                    ValidationIssue(
                        code="AMBIGUOUS_JOB_FOR_VEHICLE",
                        field="job_code",
                        message=f"Multiple active jobs found for vehicle {resolved.vehicle_registration}.",
                        candidates=[
                            ValidationCandidate(
                                entity_type="job",
                                entity_id=j.id,
                                label=f"{j.job_code}: {j.title}",
                            )
                            for j in jobs_for_vehicle
                        ],
                    )
                )

        # 3. Resolve Technician (handles name collisions and employee codes)
        checks_run.append("resolve_technician")
        if overrides.get("technician_id"):
            tech_by_id = self.db.scalar(
                select(Technician).where(
                    Technician.workshop_id == self.workshop.id,
                    (Technician.id == overrides["technician_id"]) | (Technician.employee_code == overrides["technician_id"]),
                )
            )
            if tech_by_id:
                resolved.technician_id = tech_by_id.id
                resolved.technician_code = tech_by_id.employee_code
            else:
                issues.append(
                    ValidationIssue(
                        code="UNKNOWN_TECHNICIAN",
                        field="technician_id",
                        message=f"Technician ID '{overrides['technician_id']}' not found in workshop staff.",
                    )
                )
        elif raw_tech:
            # First check direct employee_code match
            tech_by_code = self.db.scalar(
                select(Technician).where(
                    Technician.workshop_id == self.workshop.id,
                    Technician.employee_code == raw_tech.upper(),
                )
            )
            if tech_by_code:
                resolved.technician_id = tech_by_code.id
                resolved.technician_code = tech_by_code.employee_code
            else:
                # Name substring/case-insensitive match
                matching_techs = list(
                    self.db.scalars(
                        select(Technician).where(
                            Technician.workshop_id == self.workshop.id,
                            func.lower(Technician.full_name).contains(raw_tech.lower()),
                        )
                    )
                )
                if len(matching_techs) == 1:
                    resolved.technician_id = matching_techs[0].id
                    resolved.technician_code = matching_techs[0].employee_code
                elif len(matching_techs) > 1:
                    issues.append(
                        ValidationIssue(
                            code="TECHNICIAN_NAME_COLLISION",
                            field="technician_name_or_code",
                            message=f"Multiple technicians match name '{raw_tech}'. Confirmation required.",
                            candidates=[
                                ValidationCandidate(
                                    entity_type="technician",
                                    entity_id=t.id,
                                    label=f"{t.employee_code}: {t.full_name}",
                                )
                                for t in matching_techs
                            ],
                        )
                    )
                else:
                    issues.append(
                        ValidationIssue(
                            code="UNKNOWN_TECHNICIAN",
                            field="technician_name_or_code",
                            message=f"Technician '{raw_tech}' not found in workshop staff.",
                        )
                    )

        # 4. Resolve Part
        checks_run.append("resolve_part")
        if raw_part:
            part_by_sku = self.db.scalar(
                select(Part).where(
                    Part.workshop_id == self.workshop.id,
                    Part.sku == raw_part.upper(),
                )
            )
            if part_by_sku:
                resolved.part_id = part_by_sku.id
                resolved.part_sku = part_by_sku.sku
            else:
                matching_parts = list(
                    self.db.scalars(
                        select(Part).where(
                            Part.workshop_id == self.workshop.id,
                            func.lower(Part.name).contains(raw_part.lower()),
                        )
                    )
                )
                if len(matching_parts) == 1:
                    resolved.part_id = matching_parts[0].id
                    resolved.part_sku = matching_parts[0].sku
                elif len(matching_parts) > 1:
                    issues.append(
                        ValidationIssue(
                            code="AMBIGUOUS_PART",
                            field="part_sku_or_name",
                            message=f"Multiple parts match description '{raw_part}'.",
                            candidates=[
                                ValidationCandidate(
                                    entity_type="part",
                                    entity_id=p.id,
                                    label=f"{p.sku}: {p.name}",
                                )
                                for p in matching_parts
                            ],
                        )
                    )
                else:
                    issues.append(
                        ValidationIssue(
                            code="UNKNOWN_PART",
                            field="part_sku_or_name",
                            message=f"Part '{raw_part}' not found in workshop inventory.",
                        )
                    )

        # 5. Timestamp and Operational Bounds Validation
        checks_run.append("validate_timestamps")
        norm_effective_time = overrides.get("effective_time") or extracted.effective_time
        norm_duration_min = overrides.get("eta_or_duration_minutes") or extracted.eta_or_duration_minutes

        op_date = self.workshop.operational_date
        op_open = datetime.combine(op_date, self.workshop.open_time, tzinfo=self.tz)
        op_close = datetime.combine(op_date, self.workshop.close_time, tzinfo=self.tz)

        if norm_effective_time:
            if norm_effective_time.tzinfo is None:
                norm_effective_time = norm_effective_time.replace(tzinfo=self.tz)
            else:
                norm_effective_time = norm_effective_time.astimezone(self.tz)

            # Plausibility check: Compare time-of-day within workshop operating bounds (open_time to close_time)
            eff_time_of_day = norm_effective_time.time()
            if eff_time_of_day > time(self.workshop.close_time.hour, self.workshop.close_time.minute):
                # allow 2 hour grace window
                close_grace = (datetime.combine(op_date, self.workshop.close_time) + timedelta(hours=2)).time()
                if eff_time_of_day > close_grace:
                    issues.append(
                        ValidationIssue(
                            code="IMPOSSIBLE_TIMESTAMP",
                            field="effective_time",
                            message=f"Effective time {norm_effective_time.strftime('%H:%M')} is well past workshop operating hours ({self.workshop.close_time}).",
                        )
                    )
            elif eff_time_of_day < time(self.workshop.open_time.hour, self.workshop.open_time.minute):
                open_grace = (datetime.combine(op_date, self.workshop.open_time) - timedelta(hours=2)).time()
                if eff_time_of_day < open_grace:
                    issues.append(
                        ValidationIssue(
                            code="IMPOSSIBLE_TIMESTAMP",
                            field="effective_time",
                            message=f"Effective time {norm_effective_time.strftime('%H:%M')} is before workshop operational opening ({self.workshop.open_time}).",
                        )
                    )

        if norm_duration_min is not None and norm_duration_min < 0:
            issues.append(
                ValidationIssue(
                    code="INVALID_DURATION",
                    field="eta_or_duration_minutes",
                    message="ETA or duration delay cannot be negative.",
                )
            )

        # 6. Event-Type Specific Requirements
        checks_run.append("check_event_requirements")
        ev_type = extracted.event_type

        if ev_type == DisruptionEventType.PART_DELAY:
            if not resolved.part_id:
                issues.append(
                    ValidationIssue(
                        code="MISSING_PART_REFERENCE",
                        field="part_id",
                        message="Part delay event requires a valid spare part reference.",
                    )
                )
            if not norm_duration_min and not norm_effective_time:
                issues.append(
                    ValidationIssue(
                        code="MISSING_ETA",
                        field="effective_time",
                        message="Part delay event must specify delay minutes or new arrival time.",
                    )
                )

        elif ev_type == DisruptionEventType.TECHNICIAN_ABSENCE:
            if not resolved.technician_id:
                issues.append(
                    ValidationIssue(
                        code="MISSING_TECHNICIAN_REFERENCE",
                        field="technician_id",
                        message="Technician absence event requires a verified technician.",
                    )
                )

        elif ev_type == DisruptionEventType.CUSTOMER_NO_SHOW:
            if not resolved.job_id and not resolved.vehicle_id:
                issues.append(
                    ValidationIssue(
                        code="MISSING_JOB_OR_VEHICLE",
                        field="vehicle_id",
                        message="Customer no-show requires identifying the vehicle or appointment job.",
                    )
                )

        elif ev_type == DisruptionEventType.JOB_OVERRUN:
            if not resolved.job_id:
                issues.append(
                    ValidationIssue(
                        code="MISSING_JOB_REFERENCE",
                        field="job_id",
                        message="Job overrun event must resolve to an existing workshop job.",
                    )
                )
            if not norm_duration_min:
                issues.append(
                    ValidationIssue(
                        code="MISSING_OVERRUN_MINUTES",
                        field="eta_or_duration_minutes",
                        message="Job overrun requires specifying additional duration in minutes.",
                    )
                )

        # 7. Duplicate Event Detection
        checks_run.append("check_duplicate_fingerprint")
        eff_str = norm_effective_time.isoformat() if norm_effective_time else (str(norm_duration_min) if norm_duration_min else None)
        fingerprint = compute_event_fingerprint(
            self.workshop.id,
            ev_type.value,
            resolved.vehicle_registration,
            resolved.job_code,
            resolved.part_sku,
            resolved.technician_code,
            eff_str,
        )

        existing_dup = self.db.scalar(
            select(DisruptionEvent).where(
                DisruptionEvent.workshop_id == self.workshop.id,
                DisruptionEvent.event_fingerprint == fingerprint,
                DisruptionEvent.status.in_(["received", "validated", "awaiting_approval", "committed"]),
                DisruptionEvent.id != (current_event_id or ""),
            )
        )
        is_duplicate = existing_dup is not None

        if is_duplicate:
            issues.append(
                ValidationIssue(
                    code="DUPLICATE_EVENT",
                    message=f"Duplicate event already registered (Event ID: {existing_dup.id}).",
                )
            )

        # 8. Determine Validation Outcome
        has_critical_rejection = any(
            i.code in (
                "UNKNOWN_PART",
                "UNKNOWN_VEHICLE",
                "UNKNOWN_JOB",
                "UNKNOWN_TECHNICIAN",
                "IMPOSSIBLE_TIMESTAMP",
                "INVALID_DURATION",
                "DUPLICATE_EVENT",
            )
            for i in issues
        )

        has_confirmation_needed = any(
            i.code in (
                "AMBIGUOUS_VEHICLE",
                "AMBIGUOUS_JOB_FOR_VEHICLE",
                "TECHNICIAN_NAME_COLLISION",
                "AMBIGUOUS_PART",
                "MISSING_PART_REFERENCE",
                "MISSING_TECHNICIAN_REFERENCE",
                "MISSING_JOB_OR_VEHICLE",
                "MISSING_JOB_REFERENCE",
                "MISSING_ETA",
                "MISSING_OVERRUN_MINUTES",
            )
            for i in issues
        )

        if has_critical_rejection:
            outcome = ValidationOutcome.REJECTED
        elif has_confirmation_needed or extracted.requires_confirmation:
            outcome = ValidationOutcome.NEEDS_CONFIRMATION
        else:
            outcome = ValidationOutcome.ACCEPTED

        return DeterministicValidationResult(
            outcome=outcome,
            resolved_entities=resolved,
            issues=issues,
            checks_run=checks_run,
            normalized_effective_time=norm_effective_time,
            normalized_eta_minutes=norm_duration_min,
            is_duplicate=is_duplicate,
            duplicate_of_event_id=existing_dup.id if existing_dup else None,
        )
