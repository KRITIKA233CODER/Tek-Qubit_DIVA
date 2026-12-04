# GARAGEOS — Data Model & Operational Digital Twin

> **Status:** Phase 0 Architecture Specification. Defines the relational schema, operational truth model, state machines, and deterministic seed specification to be implemented in Phase 1.

---

## 1. Entity-Relationship Overview

```mermaid
erDiagram
    workshops ||--o{ bays : has
    workshops ||--o{ technicians : employs
    workshops ||--o{ customers : serves
    workshops ||--o{ vehicles : services
    workshops ||--o{ parts : stocks
    workshops ||--o{ jobs : manages
    workshops ||--o{ schedule_versions : tracks
    workshops ||--o{ disruption_events : receives
    workshops ||--o{ audit_logs : records

    technicians ||--o{ technician_skills : possesses
    customers ||--o{ vehicles : owns
    vehicles ||--o{ jobs : undergoes

    jobs ||--o{ job_dependencies : "precedes / depends_on"
    jobs ||--o{ job_parts : requires
    parts ||--o{ job_parts : allocated_to
    jobs ||--o| customer_promises : commits_to

    schedule_versions ||--o{ assignments : contains
    jobs ||--o{ assignments : scheduled_as
    bays ||--o{ assignments : hosts
    technicians ||--o{ assignments : executes

    disruption_events }o--o| schedule_versions : "base / resulting"
```

---

## 2. Operational Truth Model: Planned vs Reported vs Verified State

A core failure mode in workshop software is conflating **what the schedule planned**, **what someone typed/reported on WhatsApp or a tablet**, and **what has been verified**. GARAGEOS models these three state planes separately wherever operational drift can occur:

| Plane | Column Naming | Source of Truth | Example |
|---|---|---|---|
| **Planned State** | `planned_state` | Latest committed `schedule_version` | Assignment `A-04` is `scheduled` for Bay 2, `10:00–11:30 IST` |
| **Reported State** | `reported_state` | Technician tablet tap, advisor input, or parsed WhatsApp message | Technician reports `in_progress` or part vendor reports `delayed` |
| **Verified State** | `verified_state` | Manager confirmation, QC sign-off, or physical check-in/gate log | Supervisor verifies `bay_occupied` / `completed` / `parts_received` |

### Why Separate Them?
1. **In-progress protection**: The solver freezes jobs based on `verified_state` / confirmed `reported_state`, never silently moving a car already on a hydraulic lift.
2. **Drift detection**: When `reported_state != planned_state` (e.g., job still `not_started` 20 minutes after `planned_start`), the system detects schedule drift without corrupting the committed baseline plan.
3. **Audit clarity**: Disputes over SLA misses preserve what was promised (`customer_promises`), what was planned (`planned_state`), what was reported (`reported_state`), and what was verified (`verified_state`).

---

## 3. Core Tables Specification (15 Tables)

All tables include:
- Primary key `id` (UUID/string-36 or integer surrogate; deterministic UUIDv5/fixed IDs used in seed data).
- `created_at` (`DateTime(timezone=True)`, non-null, server default UTC).
- `updated_at` (`DateTime(timezone=True)`, non-null, server default UTC, auto-updated).

### 3.1 `workshops`
Stores workshop configuration, operating hours, currency/timezone, and optimistic concurrency pointer.
- **Columns**: `id` (PK), `code` (unique), `name`, `city`, `state`, `timezone` (default `Asia/Kolkata`), `currency` (default `INR`), `open_time` (`08:30`), `close_time` (`19:30`), `operational_date`, `active_schedule_version_id` (nullable FK → `schedule_versions.id`), `auto_execute_low_risk` (bool), `planned_state`, `reported_state`, `verified_state`, timestamps.
- **Constraints**: Unique `code`.

### 3.2 `bays`
Physical service bays with strict compatibility constraints.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `code` (e.g., `BAY-01`), `name`, `bay_type` (`general_service`, `mechanical_lift`, `ev_diagnostics`, `ac_electrical`, `wheel_alignment`), `supported_job_types` (JSON list), `capacity` (int, default `1`), `is_active` (bool), `planned_state`, `reported_state`, `verified_state`, timestamps.
- **Constraints**: Unique `(workshop_id, code)`. Index on `(workshop_id, bay_type)`.

### 3.3 `technicians`
Workshop technicians with daily shift windows and hourly labor cost in INR.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `employee_code`, `full_name`, `phone`, `shift_start` (time, IST), `shift_end` (time, IST), `hourly_rate_inr` (`Numeric(10, 2)`), `is_active` (bool), `planned_state` (`available`/`on_shift`/`off_shift`), `reported_state` (`present`/`late`/`absent`/`on_break`), `verified_state` (`present`/`absent`/`verified_on_floor`), timestamps.
- **Constraints**: Unique `(workshop_id, employee_code)`. Index on `(workshop_id, is_active)`.

### 3.4 `technician_skills`
Capability matrix mapping technicians to core and specialist skill categories.
- **Columns**: `id` (PK), `technician_id` (FK → `technicians.id` CASCADE), `skill_code` (e.g., `general_service`, `brake_suspension`, `engine_mechanical`, `wheel_alignment`, `ev_hv_diagnostics`, `adas_ecu_calibration`), `skill_category` (`core` | `specialist`), `proficiency_level` (int `1..5`), `is_certified` (bool), timestamps.
- **Constraints**: Unique `(technician_id, skill_code)`. Index on `(skill_code, skill_category)`.

### 3.5 `customers`
Customer profile, preferred language (`en`/`hi`), and SLA tier.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `customer_code`, `full_name`, `phone`, `preferred_language` (`en` | `hi`), `whatsapp_opt_in` (bool), `tier` (`standard` | `priority` | `fleet`), timestamps.
- **Constraints**: Unique `(workshop_id, customer_code)`. Index on `(workshop_id, phone)`.

### 3.6 `vehicles`
Indian vehicles registered to customers.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `customer_id` (FK → `customers.id`), `registration_number` (e.g., `KA-01-MJ-4821`), `make`, `model`, `fuel_type` (`petrol` | `diesel` | `ev` | `hybrid` | `cng`), `year`, `odometer_km`, timestamps.
- **Constraints**: Unique `(workshop_id, registration_number)`. Index on `customer_id`.

### 3.7 `jobs`
Service work items representing vehicle jobs to be dispatched.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `vehicle_id` (FK → `vehicles.id`), `job_code` (e.g., `JOB-001`), `title`, `description`, `job_type`, `required_skill_code`, `min_skill_level` (int), `required_bay_type`, `estimated_duration_min` (int > 0), `priority` (`critical` | `high` | `normal` | `low`), `priority_weight` (int), `estimated_cost_inr` (`Numeric(12, 2)`), `is_walk_in` (bool), `earliest_start_at` (DateTime), `planned_state`, `reported_state`, `verified_state`, timestamps.
- **Constraints**: Unique `(workshop_id, job_code)`. Indexes on `(workshop_id, priority)`, `(workshop_id, required_skill_code)`, `(vehicle_id)`.

### 3.8 `job_dependencies`
Directed acyclic dependency edges between jobs (`predecessor_job_id` → `successor_job_id`).
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `predecessor_job_id` (FK → `jobs.id` CASCADE), `successor_job_id` (FK → `jobs.id` CASCADE), `dependency_type` (`finish_to_start` | `inspection_before_repair`), `min_gap_min` (int, default `0`), `is_hard` (bool, default `true`), timestamps.
- **Constraints**: Unique `(predecessor_job_id, successor_job_id)`. Check constraint `predecessor_job_id != successor_job_id`. Indexes on both job FKs.

### 3.9 `parts`
Spare parts inventory with INR pricing and planned/reported/verified stock counts.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `sku`, `name`, `category`, `unit_price_inr` (`Numeric(10, 2)`), `quantity_on_hand` (int >= 0), `reserved_quantity` (int >= 0), `reorder_level` (int >= 0), `supplier_lead_time_hours` (int), `planned_state` (`in_stock` | `low_stock` | `ordered` | `delayed`), `reported_state`, `verified_state`, `expected_arrival_at` (nullable DateTime), timestamps.
- **Constraints**: Unique `(workshop_id, sku)`.

### 3.10 `job_parts`
Bill of materials linking jobs to required spare parts.
- **Columns**: `id` (PK), `job_id` (FK → `jobs.id` CASCADE), `part_id` (FK → `parts.id` RESTRICT), `quantity_required` (int > 0), `planned_state` (`allocated` | `pending_stock`), `reported_state` (`picked` | `delayed` | `unavailable`), `verified_state` (`installed` | `verified_available` | `unverified`), timestamps.
- **Constraints**: Unique `(job_id, part_id)`.

### 3.11 `schedule_versions`
Immutable versioned snapshots of the workshop schedule.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `version_number` (int >= 1), `parent_version_id` (nullable FK → `schedule_versions.id`), `trigger_event_id` (nullable FK → `disruption_events.id`), `label`, `status` (`draft` | `proposed` | `active` | `superseded` | `rejected`), `is_active` (bool), `solver_status` (`baseline` | `optimal` | `feasible` | `infeasible`), `stability_score` (float), `total_delay_min` (int), `created_by`, timestamps.
- **Constraints**: Unique `(workshop_id, version_number)`. Index on `(workshop_id, is_active)`.

### 3.12 `assignments`
Every dispatch assignment belongs strictly to a `schedule_version`.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `schedule_version_id` (FK → `schedule_versions.id` CASCADE, **NOT NULL**), `job_id` (FK → `jobs.id` CASCADE), `bay_id` (FK → `bays.id`), `technician_id` (FK → `technicians.id`), `planned_start_at` (DateTime), `planned_end_at` (DateTime), `actual_start_at` (nullable DateTime), `actual_end_at` (nullable DateTime), `is_locked` (bool), `planned_state` (`scheduled` | `rescheduled` | `cancelled`), `reported_state` (`pending` | `in_progress` | `paused` | `completed`), `verified_state` (`unverified` | `verified_in_bay` | `verified_completed`), timestamps.
- **Constraints**: Unique `(schedule_version_id, job_id)`. Check `planned_end_at > planned_start_at`. Indexes on `(schedule_version_id, bay_id, planned_start_at)` and `(schedule_version_id, technician_id, planned_start_at)`.

### 3.13 `customer_promises`
Committed completion/delivery windows for each vehicle job.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `job_id` (FK → `jobs.id` CASCADE, unique), `customer_id` (FK → `customers.id`), `promised_at` (DateTime, IST-aware), `grace_window_min` (int, default `15`), `sla_penalty_inr` (`Numeric(10, 2)`), `planned_state` (`on_track` | `at_risk` | `breached`), `reported_state` (`communicated` | `acknowledged` | `renegotiation_needed`), `verified_state` (`honored` | `breached` | `pending`), `last_notified_at` (nullable DateTime), timestamps.
- **Constraints**: Unique `job_id`. Index on `(workshop_id, promised_at)`.

### 3.14 `disruption_events`
Inbound workshop disruptions, idempotency tracking, parsed structure, and lifecycle status.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `idempotency_key` (string), `event_type` (`part_delay` | `technician_absent` | `customer_no_show` | `walk_in_arrival` | `bay_outage` | `job_overrun`), `source_channel` (`api` | `whatsapp` | `sms` | `ui` | `system`), `raw_payload` (JSON), `normalized_payload` (JSON), `status` (`received` | `validated` | `impact_calculated` | `optimized` | `awaiting_approval` | `committed` | `rejected` | `failed`), `base_schedule_version_id` (nullable FK → `schedule_versions.id`), `resulting_schedule_version_id` (nullable FK → `schedule_versions.id`), `requires_approval` (bool), `explanation_summary` (text), `error_detail` (nullable text), timestamps.
- **Constraints**: Unique `(workshop_id, idempotency_key)`. Index on `(workshop_id, status, created_at)`.

### 3.15 `audit_logs`
Append-only operational audit ledger for compliance, replay, and debugging.
- **Columns**: `id` (PK), `workshop_id` (FK → `workshops.id`), `actor_type` (`system` | `manager` | `technician` | `customer` | `solver` | `llm_parser`), `actor_id`, `action` (e.g., `seed.initialized`, `schedule.committed`, `assignment.updated`, `demo.reset`, `disruption.processed`), `entity_type`, `entity_id`, `schedule_version_id` (nullable FK → `schedule_versions.id`), `before_state` (nullable JSON), `after_state` (nullable JSON), `metadata_json` (nullable JSON), `created_at` (DateTime), `updated_at` (DateTime).
- **Indexes**: `(workshop_id, created_at)`, `(entity_type, entity_id)`.

---

## 4. Key State Machines

### Job & Assignment Operational States
- **`planned_state`**: `unscheduled` → `scheduled` → `rescheduled` | `deferred` | `cancelled`
- **`reported_state`**: `not_started` → `checked_in` → `in_progress` → `paused_waiting_part` | `completed` | `no_show`
- **`verified_state`**: `unverified` → `verified_checked_in` → `verified_in_bay` → `verified_qc_passed` | `verified_delivered`

### Schedule Version Lifecycle
`draft` → `proposed` → `active` → `superseded` (or `proposed` → `rejected`). Exactly one `schedule_version` per workshop may have `is_active = true` at any time.

---

## 5. Deterministic Seed Specification (Indian Workshop Baseline)

Every `reset-demo` restores the exact same baseline operational date (`2026-11-28`, `Asia/Kolkata`):

- **1 Workshop**: *GarageOS AutoCare — Koramangala Hub* (Bengaluru, `Asia/Kolkata`, `INR`, hours `08:30–19:30 IST`).
- **5 Bays**:
  1. `BAY-01` — Express Lube & PMS Bay 1 (`general_service`)
  2. `BAY-02` — Express Lube & PMS Bay 2 (`general_service`)
  3. `BAY-03` — Heavy Mechanical & Hydraulic Lift Bay (`mechanical_lift`)
  4. `BAY-04` — EV High-Voltage & ECU Diagnostics Bay (`ev_diagnostics`)
  5. `BAY-05` — Wheel Alignment, ADAS & AC Bay (`wheel_alignment`)
- **6 Technicians** (with **2 specialist skill categories**: `ev_hv_diagnostics` and `adas_ecu_calibration`, alongside 4 core skills):
  1. `TECH-01` Rajesh Nair (Shift `08:30–17:30`, `₹450/hr`) — Core: `general_service`, `brake_suspension`
  2. `TECH-02` Suresh Gowda (Shift `08:30–17:30`, `₹520/hr`) — Core: `engine_mechanical`, `brake_suspension`
  3. `TECH-03` Vikram Sharma (Shift `09:00–18:00`, `₹680/hr`) — **Specialist**: `ev_hv_diagnostics`; Core: `general_service`
  4. `TECH-04` Priya Menon (Shift `09:30–18:30`, `₹720/hr`) — **Specialist**: `adas_ecu_calibration`; Core: `wheel_alignment`
  5. `TECH-05` Amit Verma (Shift `08:30–17:30`, `₹420/hr`) — Core: `general_service`, `wheel_alignment`
  6. `TECH-06` Karthik Reddy (Shift `10:00–19:00`, `₹580/hr`) — **Specialist**: `ev_hv_diagnostics` (backup L3), `adas_ecu_calibration` (backup L3); Core: `engine_mechanical`
- **8 Parts** (INR unit prices, sufficient baseline stock for all 10 jobs):
  1. `PRT-OIL-5W30`: Synthetic Engine Oil 5W-30 (4L) — ₹2,450
  2. `PRT-FLT-OIL`: OEM Spin-On Oil Filter — ₹480
  3. `PRT-BRK-PAD`: Ceramic Front Brake Pad Set — ₹3,200
  4. `PRT-CLU-KIT`: Dual-Mass Clutch & Release Kit — ₹11,500
  5. `PRT-EV-COOL`: EV Battery Thermal Coolant (2L) — ₹1,850
  6. `PRT-AC-COMP`: Inverter AC Compressor Assembly — ₹14,800
  7. `PRT-CAM-SENS`: Front ADAS Radar/Camera Calibration Target Kit — ₹2,100
  8. `PRT-SUS-ARM`: Lower Control Arm Bushing Pair — ₹2,950
- **10 Vehicle Jobs**, **Job Dependencies**, **Customer Promises**, & **Schedule Version 1**:
  - 10 realistic service jobs across Indian vehicles (`KA-01-MJ-4821`, `KA-05-NB-1192`, etc.) with 30–150 min durations, explicit priority tiers, INR estimates, part allocations, and at least 3 explicit `job_dependencies` chains (e.g., EV battery health diagnostic → thermal coolant service; suspension arm replacement → wheel alignment & ADAS calibration; engine inspection → clutch assembly replacement).
  - All 10 jobs assigned in **Schedule Version 1** (`is_active=True`, `version_number=1`) with **zero** hard-constraint violations.
