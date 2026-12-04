# GARAGEOS — API & WebSocket Contracts

> **Status:** Phase 0 Master Contract Specification.
> Endpoints are tagged by implementation phase: **[Phase 1]** (Operational Digital Twin & Persistence) vs **[Phase 2–3]** (Impact, CP-SAT Optimization, LangGraph Orchestration, Notifications).

---

## 1. General Conventions

- **Base URL**: `/api/v1`
- **Content Type**: `application/json; charset=utf-8`
- **Timestamps**: ISO-8601 timezone-aware strings, serialized in `Asia/Kolkata` (`+05:30`) for workshop responses (e.g., `2026-11-28T10:30:00+05:30`).
- **Monetary Values**: Decimal strings or numbers representing **INR** (`₹`) with 2 decimal places (`"2450.00"`).
- **Idempotency**: Write endpoints for disruptions/commits accept `Idempotency-Key` header or `idempotency_key` body field.
- **Error Envelope**:
```json
{
  "error": {
    "code": "VERSION_CONFLICT",
    "message": "Expected schedule_version_id does not match active workshop schedule.",
    "details": {
      "expected_version_id": "...",
      "active_version_id": "..."
    }
  }
}
```

---

## 2. Phase 1 Endpoints — Digital Twin & Persistence

### 2.1 Health Check
- `GET /health` **[Phase 1]**
  - Verifies API liveness and database connectivity (`SELECT 1`).
  - Response `200 OK`: `{"status": "ok", "database": "connected", "timezone": "Asia/Kolkata"}`

### 2.2 Workshop Configuration & Normalized Snapshot
- `GET /api/v1/workshop` **[Phase 1]**
  - Returns active workshop record, operating hours, `active_schedule_version_id`, and live DB-computed operational summary counts (no hardcoded counts).
- `PATCH /api/v1/workshop` **[Phase 1]**
  - Updates workshop configuration (`name`, `open_time`, `close_time`, `auto_execute_low_risk`, `reported_state`, `verified_state`). Writes `audit_logs`.
- `GET /api/v1/workshop/snapshot` **[Phase 1]**
  - Single normalized endpoint returning the complete operational digital twin for the frontend from live DB state:
```json
{
  "snapshot_at": "2026-11-28T14:55:00+05:30",
  "workshop": { "...": "..." },
  "active_schedule_version": { "...": "..." },
  "bays": [ "...5 bay objects with planned/reported/verified states..." ],
  "technicians": [ "...6 technician objects with shift windows and states..." ],
  "technician_skills": [ "...skill matrix entries including category=core|specialist..." ],
  "customers": [ "..." ],
  "vehicles": [ "..." ],
  "jobs": [ "...10 job objects with planned/reported/verified states..." ],
  "job_dependencies": [ "...DAG edges..." ],
  "parts": [ "...8 spare parts with stock, reserved, INR price..." ],
  "job_parts": [ "...bill of materials per job..." ],
  "customer_promises": [ "...promised_at, sla_penalty_inr, states..." ],
  "assignments": [ "...assignments belonging to active_schedule_version..." ],
  "schedule_versions": [ "...version history..." ],
  "disruption_events": [ "...recent disruption events..." ],
  "recent_audit_logs": [ "...latest audit entries..." ],
  "metrics": {
    "total_bays": 5,
    "active_bays": 5,
    "total_technicians": 6,
    "active_technicians": 6,
    "specialist_skill_categories": 2,
    "total_jobs": 10,
    "scheduled_jobs": 10,
    "in_progress_jobs": 0,
    "completed_jobs": 0,
    "total_parts": 8,
    "low_stock_parts": 0,
    "promises_at_risk": 0,
    "open_disruptions": 0,
    "total_estimated_revenue_inr": "72400.00"
  }
}
```
  - All `metrics` fields are computed directly via SQL queries over persisted rows.
- `GET /api/v1/customers` **[Phase 1]** — List workshop customers ordered by `customer_code`.
- `GET /api/v1/vehicles` **[Phase 1]** — List registered Indian vehicles ordered by `registration_number`.
- `GET /api/v1/audit-logs` **[Phase 1]** — List recent immutable audit log entries (`?limit=50`).

### 2.3 Technicians & Skill Matrix
- `GET /api/v1/technicians` **[Phase 1]** — List technicians with nested `skills`.
- `POST /api/v1/technicians` **[Phase 1]** — Create technician (and optional initial skills).
- `GET /api/v1/technicians/{technician_id}` **[Phase 1]** — Get technician + skills + active assignments.
- `PATCH /api/v1/technicians/{technician_id}` **[Phase 1]** — Update shift window, INR rate, active status, `reported_state` / `verified_state`.
- `DELETE /api/v1/technicians/{technician_id}` **[Phase 1]** — Delete technician (fails with `409` if referenced by active assignments).
- `PUT /api/v1/technicians/{technician_id}/skills` **[Phase 1]** — Upsert skill matrix entries (`skill_code`, `skill_category`, `proficiency_level`, `is_certified`).

### 2.4 Bays
- `GET /api/v1/bays` **[Phase 1]** — List bays ordered by `code`.
- `POST /api/v1/bays` **[Phase 1]** — Create bay.
- `GET /api/v1/bays/{bay_id}` **[Phase 1]** — Get bay details.
- `PATCH /api/v1/bays/{bay_id}` **[Phase 1]** — Update bay capabilities, `is_active`, `planned_state`/`reported_state`/`verified_state`.
- `DELETE /api/v1/bays/{bay_id}` **[Phase 1]** — Delete bay (guarded against active assignments).

### 2.5 Jobs, Dependencies & Customer Promises
- `GET /api/v1/jobs` **[Phase 1]** — List jobs with vehicle, customer promise, required parts, and dependencies. Supports filtering by `priority`, `planned_state`, `reported_state`, `verified_state`.
- `POST /api/v1/jobs` **[Phase 1]** — Create job (plus optional `job_parts`, `dependencies`, `customer_promise`).
- `GET /api/v1/jobs/{job_id}` **[Phase 1]** — Full job detail.
- `PATCH /api/v1/jobs/{job_id}` **[Phase 1]** — Update job attributes or `planned_state` / `reported_state` / `verified_state`.
- `DELETE /api/v1/jobs/{job_id}` **[Phase 1]** — Delete job (guarded if locked/in-progress).

### 2.6 Parts Inventory
- `GET /api/v1/parts` **[Phase 1]** — List spare parts with INR unit price, `quantity_on_hand`, `reserved_quantity`, and operational states.
- `POST /api/v1/parts` **[Phase 1]** — Create part.
- `GET /api/v1/parts/{part_id}` **[Phase 1]** — Get part details and referencing jobs.
- `PATCH /api/v1/parts/{part_id}` **[Phase 1]** — Update stock levels, ETA, INR price, or states.
- `DELETE /api/v1/parts/{part_id}` **[Phase 1]** — Delete unreferenced part (`409` if referenced in `job_parts`).

### 2.7 Schedule Versions & Assignments
- `GET /api/v1/schedule-versions` **[Phase 1]** — List schedule versions ordered by `version_number` desc.
- `POST /api/v1/schedule-versions` **[Phase 1]** — Create a new draft/proposed schedule version.
- `GET /api/v1/schedule-versions/{version_id}` **[Phase 1]** — Get schedule version with all its assignments.
- `PATCH /api/v1/schedule-versions/{version_id}` **[Phase 1]** — Update status or activate version (optimistic check via `expected_active_version_id`).
- `GET /api/v1/assignments` **[Phase 1]** — List assignments (defaults to active `schedule_version_id`; optional `?schedule_version_id=...`).
- `POST /api/v1/assignments` **[Phase 1]** — Create assignment (**requires** `schedule_version_id`).
- `GET /api/v1/assignments/{assignment_id}` **[Phase 1]** — Get assignment detail.
- `PATCH /api/v1/assignments/{assignment_id}` **[Phase 1]** — Update assignment times/resources or `planned_state`/`reported_state`/`verified_state`.
- `DELETE /api/v1/assignments/{assignment_id}` **[Phase 1]** — Remove assignment.

### 2.8 Demo / Admin Reset Endpoint
- `POST /api/v1/admin/reset-demo` **[Phase 1]**
  - **Access Control**:
    1. Requires `GARAGEOS_ALLOW_DEMO_RESET=true` (returns `403 Forbidden` otherwise).
    2. Requires header `X-Admin-Token: <configured token>` (returns `401 Unauthorized` / `403 Forbidden` if missing or invalid).
  - **Behavior**: Atomically clears workshop tables and re-seeds the exact deterministic Indian workshop baseline (`Schedule Version 1`, 5 bays, 6 technicians, 10 jobs, 8 parts, dependencies, promises, and `audit_logs` entry `demo.reset`).
  - **Response `200 OK`**: Summary of seeded entity counts + `active_schedule_version_id`.

---

## 3. Phase 2–3 Endpoints — Disruptions, Solver & Execution *(Planned)*

- `POST /api/v1/events` **[Phase 3]** — Submit structured `DisruptionEvent` (`part_delay`, `technician_absent`, `customer_no_show`, `walk_in_arrival`, `bay_outage`) with `idempotency_key`. Triggers LangGraph orchestration.
- `POST /api/v1/events/ingest-text` **[Phase 3]** — Submit unstructured Hinglish/English/WhatsApp text; invokes structured-output LLM parser, validates schema, then executes orchestration pipeline.
- `GET /api/v1/events/{event_id}` **[Phase 3]** — Returns event status, NetworkX `ImpactReport`, candidate CP-SAT schedule alternatives, trade-off metrics, and LLM explanation.
- `POST /api/v1/events/{event_id}/approve` **[Phase 3]** — Manager approves/rejects a proposed `schedule_version_id` with optimistic lock `expected_active_version_id`.
- `POST /api/v1/optimizer/solve` **[Phase 2]** — Internal/sync trigger for isolated CP-SAT solver worker against a specified `schedule_version_id` and disruption context.
- `GET /api/v1/audit-logs` **[Phase 1/3]** — Paginated read of immutable `audit_logs`.

---

## 4. WebSocket Contract *(Phase 3)*

- `WS /ws/workshops/{workshop_id}`
- Server-pushed JSON envelope:
```json
{
  "event": "schedule.committed",
  "workshop_id": "...",
  "schedule_version_id": "...",
  "timestamp": "2026-11-28T15:10:00+05:30",
  "payload": {}
}
```
- **Event Types**: `snapshot.refresh`, `disruption.received`, `impact.calculated`, `proposal.awaiting_approval`, `schedule.committed`, `assignment.state_updated`, `notification.dispatched`.
