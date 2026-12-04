"""Comprehensive test suite for Phase 2: Event Intelligence Agent and Deterministic Validation."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.agents.event_extractor import MockLLMExtractor
from backend.events.validator import DeterministicEventValidator
from backend.schemas.events import (
    DisruptionEventType,
    EventSourceMetadata,
    ExtractedEntityIdentifiers,
    ExtractedEventPayload,
    ValidationOutcome,
)
from database.models import DisruptionEvent, Part, Technician, Vehicle, Workshop


@pytest.mark.anyio
async def test_llm_extractor_mock_all_five_event_types() -> None:
    """Mock LLM adapter should extract all 5 required disruption types correctly."""
    extractor = MockLLMExtractor()
    source = EventSourceMetadata(channel="whatsapp", sender="+91-98800-11111")
    tz = ZoneInfo("Asia/Kolkata")
    ref = datetime(2026, 11, 28, 10, 0, tzinfo=tz)

    # 1. Part Delay
    res1 = await extractor.extract("Brake pads arriving 90 minutes late for KA-01-MJ-4821", source, ref)
    assert res1.event_type == DisruptionEventType.PART_DELAY
    assert res1.eta_or_duration_minutes == 90
    assert res1.affected_entities.part_sku_or_name == "PRT-BRK-PAD"
    assert res1.affected_entities.vehicle_registration == "KA-01-MJ-4821"

    # 2. Technician Absence
    res2 = await extractor.extract("Rajesh is unavailable today due to fever", source, ref)
    assert res2.event_type == DisruptionEventType.TECHNICIAN_ABSENCE
    assert res2.affected_entities.technician_name_or_code == "Rajesh"

    # 3. Customer No-Show
    res3 = await extractor.extract("Vehicle KA-05-NB-1192 has not arrived for its 10 AM booking", source, ref)
    assert res3.event_type == DisruptionEventType.CUSTOMER_NO_SHOW
    assert res3.affected_entities.vehicle_registration == "KA-05-NB-1192"

    # 4. Urgent Walk-In
    res4 = await extractor.extract("Urgent walk-in: A vehicle needs immediate brake inspection", source, ref)
    assert res4.event_type == DisruptionEventType.URGENT_WALK_IN

    # 5. Job Overrun
    res5 = await extractor.extract("JOB-003 is taking longer, need 45 minutes extra time", source, ref)
    assert res5.event_type == DisruptionEventType.JOB_OVERRUN
    assert res5.affected_entities.job_code == "JOB-003"
    assert res5.eta_or_duration_minutes == 45


def test_validator_ambiguous_registration(seeded_session: Session) -> None:
    """Ambiguous registration matches multiple vehicles -> NEEDS_CONFIRMATION."""
    workshop = seeded_session.query(Workshop).one()
    # Add second vehicle with identical alphanumeric normalized format
    cust = seeded_session.query(Vehicle).first().customer_id
    v2 = Vehicle(
        workshop_id=workshop.id,
        customer_id=cust,
        registration_number="KA 01 MJ 4821",  # duplicate normalized key
        make="Maruti",
        model="Baleno Old",
        fuel_type="petrol",
        year=2020,
    )
    seeded_session.add(v2)
    seeded_session.commit()

    validator = DeterministicEventValidator(seeded_session, workshop)
    extracted = ExtractedEventPayload(
        event_type=DisruptionEventType.CUSTOMER_NO_SHOW,
        affected_entities=ExtractedEntityIdentifiers(vehicle_registration="KA-01-MJ-4821"),
        confidence=0.9,
    )
    result = validator.validate(extracted, "no show for KA-01-MJ-4821")
    assert result.outcome == ValidationOutcome.NEEDS_CONFIRMATION
    assert any(i.code == "AMBIGUOUS_VEHICLE" for i in result.issues)


def test_validator_unknown_part(seeded_session: Session) -> None:
    """Non-existent part SKU or name -> REJECTED."""
    workshop = seeded_session.query(Workshop).one()
    validator = DeterministicEventValidator(seeded_session, workshop)

    extracted = ExtractedEventPayload(
        event_type=DisruptionEventType.PART_DELAY,
        affected_entities=ExtractedEntityIdentifiers(part_sku_or_name="NON-EXISTENT-SKU-999"),
        eta_or_duration_minutes=30,
        confidence=0.95,
    )
    result = validator.validate(extracted, "part delayed")
    assert result.outcome == ValidationOutcome.REJECTED
    assert any(i.code == "UNKNOWN_PART" for i in result.issues)


def test_validator_technician_name_collision(seeded_session: Session) -> None:
    """Multiple technicians sharing a name or prefix -> NEEDS_CONFIRMATION."""
    workshop = seeded_session.query(Workshop).one()
    # Add another technician named 'Rajesh'
    t2 = Technician(
        workshop_id=workshop.id,
        employee_code="TECH-99",
        full_name="Rajesh Sharma",
        phone="+91-99999-00000",
        shift_start=datetime.strptime("08:30", "%H:%M").time(),
        shift_end=datetime.strptime("17:30", "%H:%M").time(),
        hourly_rate_inr=500.0,
    )
    seeded_session.add(t2)
    seeded_session.commit()

    validator = DeterministicEventValidator(seeded_session, workshop)
    extracted = ExtractedEventPayload(
        event_type=DisruptionEventType.TECHNICIAN_ABSENCE,
        affected_entities=ExtractedEntityIdentifiers(technician_name_or_code="Rajesh"),
        confidence=0.9,
    )
    result = validator.validate(extracted, "Rajesh is sick today")
    assert result.outcome == ValidationOutcome.NEEDS_CONFIRMATION
    assert any(i.code == "TECHNICIAN_NAME_COLLISION" for i in result.issues)
    col_issue = next(i for i in result.issues if i.code == "TECHNICIAN_NAME_COLLISION")
    assert len(col_issue.candidates) == 2


def test_validator_wrong_or_impossible_timestamp(seeded_session: Session) -> None:
    """Timestamp outside operating bounds -> REJECTED."""
    workshop = seeded_session.query(Workshop).one()
    validator = DeterministicEventValidator(seeded_session, workshop)

    tz = ZoneInfo(workshop.timezone)
    impossible_time = datetime(2026, 11, 28, 23, 45, tzinfo=tz)

    extracted = ExtractedEventPayload(
        event_type=DisruptionEventType.PART_DELAY,
        affected_entities=ExtractedEntityIdentifiers(part_sku_or_name="PRT-BRK-PAD"),
        effective_time=impossible_time,
        confidence=0.9,
    )
    result = validator.validate(extracted, "arriving at 23:45")
    assert result.outcome == ValidationOutcome.REJECTED
    assert any(i.code == "IMPOSSIBLE_TIMESTAMP" for i in result.issues)


def test_validator_duplicate_event_detection(seeded_session: Session) -> None:
    """Duplicate message with same fingerprint -> REJECTED."""
    workshop = seeded_session.query(Workshop).one()
    validator = DeterministicEventValidator(seeded_session, workshop)

    # First event
    extracted = ExtractedEventPayload(
        event_type=DisruptionEventType.PART_DELAY,
        affected_entities=ExtractedEntityIdentifiers(part_sku_or_name="PRT-BRK-PAD"),
        eta_or_duration_minutes=60,
        confidence=0.9,
    )
    res1 = validator.validate(extracted, "brake pads delayed 60 mins")
    assert res1.outcome == ValidationOutcome.ACCEPTED

    # Save to DB as active event
    eff_str = "60"
    from backend.events.validator import compute_event_fingerprint
    fp = compute_event_fingerprint(workshop.id, "PART_DELAY", None, None, "PRT-BRK-PAD", None, eff_str)
    ev = DisruptionEvent(
        workshop_id=workshop.id,
        idempotency_key="evt-unique-123",
        event_type="PART_DELAY",
        event_fingerprint=fp,
        status="validated",
    )
    seeded_session.add(ev)
    seeded_session.commit()

    # Second identical event should be detected as duplicate
    res2 = validator.validate(extracted, "brake pads delayed 60 mins")
    assert res2.outcome == ValidationOutcome.REJECTED
    assert res2.is_duplicate is True
    assert any(i.code == "DUPLICATE_EVENT" for i in res2.issues)


def test_events_api_flow_submit_confirm_history(client: TestClient) -> None:
    """Full API integration: submit ambiguous event, verify NEEDS_CONFIRMATION, confirm it, and check history."""
    # 1. Submit ambiguous/incomplete technician absence: 'Ravi' (unknown technician)
    r1 = client.post(
        "/api/v1/events",
        json={
            "raw_text": "Ravi is unavailable today",
            "source_channel": "whatsapp",
            "sender": "+91-98801-00000",
        },
    )
    assert r1.status_code == 202
    data1 = r1.json()
    event_id = data1["id"]
    assert data1["validation_status"] == "REJECTED"
    assert "UNKNOWN_TECHNICIAN" in str(data1["validation_result"])

    # 2. Submit valid part delay event
    r2 = client.post(
        "/api/v1/events",
        json={
            "raw_text": "The brake pads for KA-01-MJ-4821 will come at 12:45",
            "source_channel": "whatsapp",
            "sender": "Vendor Express",
        },
    )
    assert r2.status_code == 202
    data2 = r2.json()
    assert data2["validation_status"] == "ACCEPTED"
    assert data2["normalized_payload"]["part_sku"] == "PRT-BRK-PAD"
    assert data2["normalized_payload"]["vehicle_registration"] == "KA-01-MJ-4821"

    # 3. Confirm/Correct the first event with real technician code
    r3 = client.post(
        f"/api/v1/events/{event_id}/confirm",
        json={
            "confirmed_by": "Senior Advisor",
            "technician_id": "TECH-01",
            "notes": "Ravi is nickname for Rajesh Nair TECH-01",
        },
    )
    assert r3.status_code == 200
    data3 = r3.json()
    assert data3["validation_status"] == "ACCEPTED"
    assert data3["status"] == "validated"

    # 4. List event history
    r4 = client.get("/api/v1/events")
    assert r4.status_code == 200
    events = r4.json()
    assert len(events) >= 2


def test_malformed_model_output_handling(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """When LLM returns malformed JSON, system gracefully stores failure without schedule mutation."""
    from backend.agents import event_extractor

    monkeypatch.setattr(
        event_extractor,
        "get_llm_extractor",
        lambda: MockLLMExtractor(force_malformed=True),
    )

    resp = client.post(
        "/api/v1/events",
        json={
            "raw_text": "Random text causing malformed JSON",
            "source_channel": "sms",
        },
    )
    assert resp.status_code == 202
    data = resp.json()
    assert data["validation_status"] == "REJECTED"
    assert "Malformed LLM response" in data["explanation_summary"]
