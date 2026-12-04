"""Strict Pydantic v2 schemas for Phase 2 Event Intelligence Agent & Deterministic Validation."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.workshop import ISTModel


class DisruptionEventType(str, Enum):
    """Five supported workshop disruption event types in Phase 2."""

    PART_DELAY = "PART_DELAY"
    TECHNICIAN_ABSENCE = "TECHNICIAN_ABSENCE"
    CUSTOMER_NO_SHOW = "CUSTOMER_NO_SHOW"
    URGENT_WALK_IN = "URGENT_WALK_IN"
    JOB_OVERRUN = "JOB_OVERRUN"


class ValidationOutcome(str, Enum):
    """Deterministic validation states (distinct from LLM extraction understanding)."""

    ACCEPTED = "ACCEPTED"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"
    REJECTED = "REJECTED"


class EventSourceMetadata(BaseModel):
    """Source channel and sender details accompanying an inbound message."""

    model_config = ConfigDict(extra="forbid")

    channel: str = Field(default="whatsapp", min_length=1, max_length=32)
    sender: str | None = Field(default=None, max_length=120)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ExtractedEntityIdentifiers(BaseModel):
    """Raw entity identifiers extracted by the LLM before DB resolution."""

    model_config = ConfigDict(extra="forbid")

    vehicle_registration: str | None = None
    job_code: str | None = None
    technician_name_or_code: str | None = None
    part_sku_or_name: str | None = None
    customer_name_or_phone: str | None = None
    bay_code: str | None = None


class ExtractedEventPayload(BaseModel):
    """Strict structured-output schema enforced on LLM extraction responses."""

    model_config = ConfigDict(extra="forbid")

    event_type: DisruptionEventType
    affected_entities: ExtractedEntityIdentifiers = Field(
        default_factory=ExtractedEntityIdentifiers
    )
    event_time: datetime | None = None
    effective_time: datetime | None = None
    eta_or_duration_minutes: int | None = None
    source: EventSourceMetadata = Field(default_factory=EventSourceMetadata)
    extracted_facts: dict[str, Any] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    uncertainty_notes: list[str] = Field(default_factory=list)
    requires_confirmation: bool = False


class EventSubmitRequest(BaseModel):
    """Inbound raw human message + source metadata submitted to Event Intelligence."""

    model_config = ConfigDict(extra="forbid")

    raw_text: str = Field(min_length=2, max_length=4000)
    source_channel: str = Field(default="whatsapp", min_length=1, max_length=32)
    sender: str | None = Field(default=None, max_length=120)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    event_time: datetime | None = None
    source_metadata: dict[str, Any] = Field(default_factory=dict)


class EventConfirmCorrectionRequest(BaseModel):
    """Manager confirmation or correction of ambiguous/missing fields."""

    model_config = ConfigDict(extra="forbid")

    confirmed_by: str = Field(default="manager", min_length=1, max_length=64)
    event_type: DisruptionEventType | None = None
    vehicle_id: str | None = None
    vehicle_registration: str | None = None
    job_id: str | None = None
    job_code: str | None = None
    technician_id: str | None = None
    part_id: str | None = None
    effective_time: datetime | None = None
    eta_or_duration_minutes: int | None = None
    notes: str | None = None


class ValidationCandidate(BaseModel):
    """Ambiguous DB candidate surfaced for manager disambiguation."""

    entity_type: str
    entity_id: str
    label: str
    details: dict[str, Any] = Field(default_factory=dict)


class ValidationIssue(BaseModel):
    """Structured rejection or confirmation issue recorded by deterministic validation."""

    code: str
    message: str
    field: str | None = None
    candidates: list[ValidationCandidate] = Field(default_factory=list)


class ResolvedEntities(BaseModel):
    """Database primary keys and codes verified against PostgreSQL/SQLite."""

    workshop_id: str
    workshop_code: str
    vehicle_id: str | None = None
    vehicle_registration: str | None = None
    job_id: str | None = None
    job_code: str | None = None
    technician_id: str | None = None
    technician_code: str | None = None
    part_id: str | None = None
    part_sku: str | None = None
    customer_id: str | None = None


class DeterministicValidationResult(BaseModel):
    """Output of deterministic DB verification (independent of LLM confidence)."""

    outcome: ValidationOutcome
    resolved_entities: ResolvedEntities
    issues: list[ValidationIssue] = Field(default_factory=list)
    checks_run: list[str] = Field(default_factory=list)
    normalized_effective_time: datetime | None = None
    normalized_eta_minutes: int | None = None
    is_duplicate: bool = False
    duplicate_of_event_id: str | None = None


class EventDetailResponse(ISTModel):
    """Complete API representation of an ingested, extracted, and validated event."""

    id: str
    workshop_id: str
    idempotency_key: str
    event_type: str
    source_channel: str
    raw_text: str
    raw_payload: dict[str, Any]
    extracted_payload: dict[str, Any]
    normalized_payload: dict[str, Any]
    validation_result: dict[str, Any]
    validation_status: str
    extraction_confidence: float | None
    event_fingerprint: str | None
    status: str
    base_schedule_version_id: str | None
    explanation_summary: str
    error_detail: str | None
    is_duplicate_replay: bool = False
    created_at: datetime
    updated_at: datetime
