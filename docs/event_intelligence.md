# Phase 2 — GARAGEOS Event Intelligence Agent

## Overview

The **Event Intelligence Agent** is the ingestion front-door of GARAGEOS. It transforms messy human messages (from WhatsApp, SMS, web UI, or shop-floor advisors) into structured, deterministic, and validated workshop disruption events.

Importantly, it **distinguishes between an event being understood (by the LLM) and an event being verified (by the database truth layer)**. An LLM confidence score is never treated as proof of truth, and LLMs are strictly forbidden from creating or mutating schedules.

---

## 1. Supported Event Types

| Event Type | Typical Example | Key Extracted Entities |
|---|---|---|
| `PART_DELAY` | *"The brake pads for KA-01-MJ-4821 will come at 12:45"* | Part SKU/Name, Vehicle/Job, New ETA or delay minutes |
| `TECHNICIAN_ABSENCE` | *"Rajesh is unavailable today due to fever"* | Technician Name/Code, Absence date/effective window |
| `CUSTOMER_NO_SHOW` | *"Vehicle KA-05-NB-1192 has not arrived for its 10 AM booking"* | Vehicle Reg / Job Code |
| `URGENT_WALK_IN` | *"Urgent walk-in: Tata Nexon EV needs immediate brake inspection"* | Vehicle make/model or reg, Service requirement |
| `JOB_OVERRUN` | *"JOB-003 is taking longer, need 45 minutes extra time"* | Job Code, Additional duration minutes |

---

## 2. Architecture & Pipeline

```text
Raw Message ("The brake pads for KA-01-MJ-4821 will come at 12:45")
    │
    ▼
[BaseLLMExtractor]
├── MockLLMExtractor (Deterministic, rule-based, for local/CI tests)
└── OpenAICompatibleLLMExtractor (Strict Pydantic JSON-schema structured output)
    │
    ▼ ExtractedEventPayload (Pydantic validated)
[DeterministicEventValidator]
├── Vehicle Resolution (normalizes Indian RTO formats, checks workshop fleet)
├── Job Resolution (resolves active jobs, detects multi-job ambiguities)
├── Technician Resolution (handles name collisions and employee codes)
├── Part Resolution (matches SKU or catalog descriptions)
├── Timestamp & Operating Window Bounds Check (flags impossible hours)
└── Duplicate Event Detection (deterministic fingerprint hashing)
    │
    ▼
ValidationOutcome:
├── ACCEPTED           ──► Enters workflow for impact analysis (Phase 3)
├── NEEDS_CONFIRMATION ──► Awaiting manager disambiguation via POST /confirm
└── REJECTED           ──► Logged with audit reason; does not mutate state
```

---

## 3. API Endpoints

- `POST /api/v1/events`: Ingest raw text and source metadata. Returns extracted and validated event.
- `GET /api/v1/events/{event_id}`: Read event detail with extracted payload, normalized payload, and validation issues.
- `POST /api/v1/events/{event_id}/confirm`: Confirm or supply missing/disambiguated fields (e.g. resolve name collision).
- `GET /api/v1/events`: List event history with filter support (`?validation_status=...&status=...`).
