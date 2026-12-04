"""FastAPI endpoints for Phase 2 Event Intelligence (submit, inspect, confirm/correct, history)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.agents.event_extractor import get_llm_extractor
from backend.api.deps import get_active_workshop, write_audit_log
from backend.events.validator import (
    DeterministicEventValidator,
    compute_event_fingerprint,
)
from backend.schemas.events import (
    EventConfirmCorrectionRequest,
    EventDetailResponse,
    EventSubmitRequest,
    ValidationOutcome,
)
from database.base import utc_now
from database.models import DisruptionEvent, Workshop
from database.session import get_db

router = APIRouter(prefix="/api/v1/events", tags=["events"])


def _event_to_response(event: DisruptionEvent, is_duplicate_replay: bool = False) -> EventDetailResponse:
    return EventDetailResponse(
        id=event.id,
        workshop_id=event.workshop_id,
        idempotency_key=event.idempotency_key,
        event_type=event.event_type,
        source_channel=event.source_channel,
        raw_text=event.raw_text,
        raw_payload=event.raw_payload,
        extracted_payload=event.extracted_payload,
        normalized_payload=event.normalized_payload,
        validation_result=event.validation_result,
        validation_status=event.validation_status,
        extraction_confidence=event.extraction_confidence,
        event_fingerprint=event.event_fingerprint,
        status=event.status,
        base_schedule_version_id=event.base_schedule_version_id,
        explanation_summary=event.explanation_summary,
        error_detail=event.error_detail,
        is_duplicate_replay=is_duplicate_replay,
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


@router.post("", response_model=EventDetailResponse, status_code=status.HTTP_202_ACCEPTED)
async def submit_raw_event(
    payload: EventSubmitRequest,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> EventDetailResponse:
    """Submit unstructured raw text + source metadata.

    The Event Intelligence Agent:
    1. Interprets unstructured text into strict ExtractedEventPayload via LLM adapter.
    2. Deterministically validates entities against database.
    3. Categorizes into ACCEPTED, NEEDS_CONFIRMATION, or REJECTED.
    4. Preserves full audit trail and extraction details.
    """
    idempotency_key = payload.idempotency_key or f"evt-{uuid.uuid4().hex[:16]}"

    # Check for existing idempotency key submission
    existing = db.scalar(
        select(DisruptionEvent).where(
            DisruptionEvent.workshop_id == workshop.id,
            DisruptionEvent.idempotency_key == idempotency_key,
        )
    )
    if existing:
        return _event_to_response(existing, is_duplicate_replay=True)

    # Step 1: LLM Extraction
    from backend.agents.event_extractor import get_llm_extractor
    extractor = get_llm_extractor()
    source_meta = {"channel": payload.source_channel, "sender": payload.sender, "metadata": payload.source_metadata}

    # Step 1: LLM Extraction
    try:
        extracted = await extractor.extract(
            raw_text=payload.raw_text,
            source=source_meta,  # type: ignore[arg-type]
            reference_time=payload.event_time,
        )
    except Exception as exc:
        event = DisruptionEvent(
            workshop_id=workshop.id,
            idempotency_key=idempotency_key,
            event_type="UNKNOWN",
            source_channel=payload.source_channel,
            raw_text=payload.raw_text,
            raw_payload=payload.model_dump(mode="json"),
            extracted_payload={},
            normalized_payload={},
            validation_result={"outcome": ValidationOutcome.REJECTED.value, "error": str(exc)},
            validation_status=ValidationOutcome.REJECTED.value,
            extraction_confidence=0.0,
            status="rejected",
            base_schedule_version_id=workshop.active_schedule_version_id,
            explanation_summary=f"LLM Extraction failed: {exc}",
            error_detail=str(exc),
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return _event_to_response(event)

    # Step 2: Deterministic Database Validation
    validator = DeterministicEventValidator(db=db, workshop=workshop)
    val_result = validator.validate(extracted=extracted, raw_text=payload.raw_text)

    # Compute fingerprint
    eff_str = (
        val_result.normalized_effective_time.isoformat()
        if val_result.normalized_effective_time
        else (str(val_result.normalized_eta_minutes) if val_result.normalized_eta_minutes else None)
    )
    fingerprint = compute_event_fingerprint(
        workshop.id,
        extracted.event_type.value,
        val_result.resolved_entities.vehicle_registration,
        val_result.resolved_entities.job_code,
        val_result.resolved_entities.part_sku,
        val_result.resolved_entities.technician_code,
        eff_str,
    )

    status_str = "validated" if val_result.outcome == ValidationOutcome.ACCEPTED else (
        "awaiting_confirmation" if val_result.outcome == ValidationOutcome.NEEDS_CONFIRMATION else "rejected"
    )

    event = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key=idempotency_key,
        event_type=extracted.event_type.value,
        source_channel=payload.source_channel,
        raw_text=payload.raw_text,
        raw_payload=payload.model_dump(mode="json"),
        extracted_payload=extracted.model_dump(mode="json"),
        normalized_payload=val_result.resolved_entities.model_dump(mode="json"),
        validation_result=val_result.model_dump(mode="json"),
        validation_status=val_result.outcome.value,
        extraction_confidence=extracted.confidence,
        event_fingerprint=fingerprint,
        status=status_str,
        base_schedule_version_id=workshop.active_schedule_version_id,
        requires_approval=val_result.outcome != ValidationOutcome.ACCEPTED,
        explanation_summary=f"Event {extracted.event_type.value} [{val_result.outcome.value}]: {payload.raw_text}",
    )
    db.add(event)
    db.flush()

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="system",
        actor_id=payload.sender or "event_intelligence",
        action="event.ingested",
        entity_type="disruption_event",
        entity_id=event.id,
        schedule_version_id=workshop.active_schedule_version_id,
        after_state={"outcome": val_result.outcome.value, "event_type": event.event_type},
    )

    db.commit()
    db.refresh(event)
    return _event_to_response(event)


@router.get("/{event_id}", response_model=EventDetailResponse)
def read_event_detail(
    event_id: str,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> EventDetailResponse:
    """Inspect full extracted details, raw text, and deterministic validation issues."""
    event = db.scalar(
        select(DisruptionEvent).where(
            DisruptionEvent.id == event_id,
            DisruptionEvent.workshop_id == workshop.id,
        )
    )
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    return _event_to_response(event)


@router.post("/{event_id}/confirm", response_model=EventDetailResponse)
def confirm_or_correct_event(
    event_id: str,
    payload: EventConfirmCorrectionRequest,
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> EventDetailResponse:
    """Confirm or supply missing/disambiguated fields for an event in NEEDS_CONFIRMATION state."""
    event = db.scalar(
        select(DisruptionEvent).where(
            DisruptionEvent.id == event_id,
            DisruptionEvent.workshop_id == workshop.id,
        )
    )
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")

    if event.validation_status == ValidationOutcome.ACCEPTED.value and event.status == "validated":
        # Already accepted
        return _event_to_response(event)

    extracted_dict = event.extracted_payload or {}
    overrides = payload.model_dump(exclude_unset=True, exclude_none=True)

    # Re-run validator with human overrides
    from backend.schemas.events import ExtractedEventPayload
    try:
        extracted = ExtractedEventPayload.model_validate(extracted_dict)
    except Exception:
        # Fallback if raw dict was empty
        extracted = ExtractedEventPayload(
            event_type=payload.event_type or event.event_type,  # type: ignore[arg-type]
            confidence=1.0,
            requires_confirmation=False,
        )

    validator = DeterministicEventValidator(db=db, workshop=workshop)
    val_result = validator.validate(
        extracted=extracted,
        raw_text=event.raw_text,
        current_event_id=event.id,
        override_entities=overrides,
    )

    # If manager confirmed explicitly and no critical blocking issues remain, mark ACCEPTED
    if val_result.outcome != ValidationOutcome.REJECTED:
        val_result.outcome = ValidationOutcome.ACCEPTED

    event.validation_status = val_result.outcome.value
    event.validation_result = val_result.model_dump(mode="json")
    event.normalized_payload = val_result.resolved_entities.model_dump(mode="json")
    event.status = "validated" if val_result.outcome == ValidationOutcome.ACCEPTED else "rejected"
    event.explanation_summary = f"Event confirmed by {payload.confirmed_by}: {payload.notes or ''}".strip()

    write_audit_log(
        db,
        workshop_id=workshop.id,
        actor_type="manager",
        actor_id=payload.confirmed_by,
        action="event.confirmed",
        entity_type="disruption_event",
        entity_id=event.id,
        schedule_version_id=workshop.active_schedule_version_id,
        after_state={"validation_status": event.validation_status, "status": event.status},
    )

    db.commit()
    db.refresh(event)
    return _event_to_response(event)


@router.get("", response_model=list[EventDetailResponse])
def list_events_history(
    validation_status: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[EventDetailResponse]:
    """List event history with extraction and validation outcomes."""
    stmt = (
        select(DisruptionEvent)
        .where(DisruptionEvent.workshop_id == workshop.id)
        .order_by(DisruptionEvent.created_at.desc())
        .limit(limit)
    )
    if validation_status:
        stmt = stmt.where(DisruptionEvent.validation_status == validation_status)
    if status:
        stmt = stmt.where(DisruptionEvent.status == status)

    events = list(db.scalars(stmt))
    return [_event_to_response(e) for e in events]
