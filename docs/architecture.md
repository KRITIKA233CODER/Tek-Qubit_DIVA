# GARAGEOS — Master System Architecture

> **Status:** Phase 0 (Product Foundation & Architecture Specification). No application runtime features have been implemented yet.

---

## 1. Product Vision & Problem Statement

**GARAGEOS** is an India-first **Autonomous Appointment and Dispatch Orchestrator** for automobile service workshops.

### The Central Problem
In real Indian automobile workshops, a morning dispatch plan rarely survives past 10:30 IST. When a spare part shipment is delayed, a specialist technician is absent, a customer is a no-show, or a high-priority walk-in arrives, the existing bay-and-technician schedule becomes **infeasible**. Manual whiteboards and static calendar tools force service advisors to guess downstream knock-on effects, leading to:
- Missed customer promised delivery times and surprise delays
- Double-booked bays or mismatched technician skills
- Cascading delays across dependent jobs (e.g., diagnostics → mechanical repair → wheel alignment)
- Unnecessary churn of unaffected appointments

### Core Differentiator
GARAGEOS performs **disruption-aware, minimal-change schedule repair** powered by:
1. **Operational Digital Twin**: Real-time relational state separating `planned_state`, `reported_state`, and `verified_state`, anchored to immutable `schedule_versions`.
2. **Dependency Graph (NetworkX)**: Directed Acyclic Graph (DAG) tracing exact upstream/downstream impact across jobs, parts, bays, technicians, and customer promises.
3. **Deterministic Constraint Solver (OR-Tools CP-SAT)**: Computes provably feasible repair schedules with explicit **schedule stability penalties** (minimal disruption to existing assignments).
4. **Controlled Autonomous Execution (LangGraph + Policy Gate)**: LLMs interpret unstructured Indian English / Hinglish / Hindi shop-floor or WhatsApp messages into structured events and explain solver trade-offs—**LLMs never invent schedules or bypass deterministic constraints**.

---

## 2. Technology Stack & Architectural Style

| Layer | Technology | Role |
|---|---|---|
| **Frontend** | Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui | Workshop Manager Dispatch Board, Technician Mobile/Tablet View, Customer Status & Notification Preview, Approval Queue |
| **Backend API & Orchestrator** | Python 3.11+, FastAPI, Pydantic v2, LangGraph | REST + WebSocket APIs, stateful disruption-response workflow, approval policy engine, audit logging |
| **LLM Integration** | Structured-output LLM adapter (JSON schema constrained) | Unstructured disruption parsing (`parts_delay`, `tech_absence`, `no_show`, `walk_in`) and human-readable trade-off explanations |
| **Graph & Impact Engine** | NetworkX | Job dependency DAG validation, topological ordering, downstream ripple/impact radius calculation |
| **Solver Module / Worker** | Google OR-Tools CP-SAT (isolated `backend/optimizer/` worker module) | Hard-constraint scheduling & minimal-disruption schedule repair |
| **Database & Migrations** | PostgreSQL (primary target; SQLite-compatible in local dev/test), SQLAlchemy 2.0, Alembic | Operational digital twin persistence, versioned schedules, audit trail |
| **Real-Time Transport** | FastAPI WebSockets | Live schedule, job state, and approval queue push updates |
| **Messaging Adapters** | WhatsApp / SMS abstraction + Simulation Adapter | India-first notifications with deterministic local simulation log when provider credentials are absent |

### Architectural Style: Modular Monolith + Separate Solver Worker
- Single cohesive repository (`garageos/`) with strict module boundaries inside `backend/` and `database/`.
- **Separate solver module/worker** (`backend/optimizer/`) invoked via an async job queue / process boundary so CPU-bound CP-SAT solves never block FastAPI event loops.
- **Explicitly excluded**: Docker, Kubernetes, Kafka, separate microservice repos, or distributed service meshes.

---

## 3. Repository Structure

```text
garageos/
├── frontend/
│   ├── app/                  # Next.js App Router pages (Manager, Technician, Customer views)
│   ├── components/           # Reusable UI primitives (shadcn/ui + domain widgets)
│   ├── features/             # Feature slices (dispatch-board, disruptions, approvals, parts)
│   └── lib/                  # Typed API client, WebSocket hooks, INR/IST formatters, i18n labels
├── backend/
│   ├── api/                  # FastAPI routers, dependency injection, WebSocket manager
│   ├── agents/               # Structured-output LLM event parser & explanation generator
│   ├── orchestration/        # LangGraph workflow graph, state machine, checkpoints
│   ├── events/               # Event schema normalization, validation, idempotency deduplication
│   ├── impact/               # NetworkX dependency & resource ripple analyzer
│   ├── optimizer/            # OR-Tools CP-SAT model, stability objective, standalone worker runner
│   ├── execution/            # Approval policy evaluator, version-checked atomic commit, audit writer
│   ├── notifications/        # WhatsApp/SMS adapter interface + Simulation Adapter + Hindi/English templates
│   └── schemas/              # Pydantic v2 request/response/snapshot/event/solver DTOs
├── database/
│   ├── models/               # SQLAlchemy 2.0 ORM models
│   ├── migrations/           # Alembic environment and versioned migration scripts
│   └── seed/                 # Deterministic Indian workshop seed generator & hard-constraint verifier
├── tests/
│   ├── unit/                 # Model constraints, DAG impact, CP-SAT solver, policy rules
│   ├── integration/          # FastAPI endpoints, DB transactions, version conflicts, WebSockets
│   └── scenarios/            # End-to-end disruption simulations (part delay, absence, no-show, walk-in)
├── docs/
│   ├── architecture.md       # System architecture, workflow, safety, failure modes, roadmap
│   ├── data-model.md         # Relational schema, state machines, operational truth model, seed spec
│   ├── optimization.md       # NetworkX impact model & OR-Tools CP-SAT mathematical formulation
│   └── api-contracts.md      # REST + WebSocket contracts, auth/guardrails, snapshot schema
└── README.md
```

---

## 4. Core Orchestration Workflow (LangGraph Pipeline)

Every disruption flows through a deterministic, auditable 11-step stateful pipeline:

```mermaid
flowchart TD
    A["1. Event Received (API / WhatsApp / UI)"] --> B["2. Normalize & Validate (Idempotency Key + LLM Structured Parse if raw text)"]
    B --> C["3. Identify Affected Jobs & Resources (NetworkX DAG + Active Schedule Lookup)"]
    C --> D["4. Calculate Impact (Downstream Cascade, SLA Risk in INR, Bay/Tech Contention)"]
    D --> E["5. Optimize Feasible Schedule (OR-Tools CP-SAT Worker: Minimal Change + Variants)"]
    E --> F["6. Compare Alternatives (Baseline vs Minimal-Disruption vs SLA-First Metrics)"]
    F --> G{"7. Apply Approval Policy"}
    G -- "Auto-Approved (Low Risk)" --> H["8. Version-Check (Optimistic Lock on active_schedule_version_id)"]
    G -- "Needs Manager Approval" --> M["Pause Workflow -> Manager Approval Queue"]
    M -- "Approved" --> H
    M -- "Rejected / Expired" --> X["Close Event as Rejected + Audit Log"]
    H -- "Version Match" --> I["9. Commit Schedule (New ScheduleVersion + Assignments + Promises)"]
    H -- "Stale Version Conflict" --> D
    I --> J["10. Notify Affected Users (Customer / Technician / Manager via Adapter)"]
    J --> K["11. Audit & Monitor Next Event"]
```

### Strict AI vs Deterministic Boundary
| Responsibility | Component | Allowed to Modify Schedule Directly? |
|---|---|---|
| Parse Hinglish/English message into typed `DisruptionEventPayload` | Structured-output LLM (`backend/agents/`) | **No** — outputs validated Pydantic DTO only |
| Trace dependency cascade & resource contention | NetworkX (`backend/impact/`) | **No** — read-only graph analysis |
| Compute feasible assignments & trade-offs | OR-Tools CP-SAT (`backend/optimizer/`) | **No** — returns candidate `ScheduleProposal` |
| Generate plain-language explanation of trade-offs | Structured-output LLM (`backend/agents/`) | **No** — cites solver metrics only |
| Evaluate autonomy policy & commit new `schedule_version` | Execution Engine (`backend/execution/`) | **Yes** — only after version-check + hard-constraint validation |

---

## 5. Safety Invariants & Guardrails

1. **Zero Hard-Constraint Relaxation**: Hard constraints (skill match, bay compatibility, shift/workshop hours, job dependencies, part availability, no double-booking, in-progress protection) are **never** converted into soft penalties. If no feasible schedule exists, the system reports explicit infeasibility diagnostics and escalates to the workshop manager.
2. **In-Progress Work Protection**: Any job/assignment with `verified_state` or `reported_state` in `in_progress` (or `completed`) has its bay, technician, and start time frozen in the solver unless explicitly unlocked by an override event (e.g., mid-job bay breakdown).
3. **No Silent Promise Changes**: `customer_promises.promised_at` cannot be pushed past the committed SLA window without either explicit manager approval (policy gate) and customer notification dispatch.
4. **Optimistic Concurrency Control**: Every schedule commit checks `expected_schedule_version_id == workshop.active_schedule_version_id` inside a serializable/transactional DB lock. Stale commits fail with `409 Conflict` and trigger re-evaluation against the latest active version.
5. **Idempotency & Auditability**: Every inbound event accepts an `idempotency_key` (unique per workshop). Every state change, solver proposal, approval decision, commit, and notification attempt writes an immutable `audit_logs` entry.
6. **Demo Safety Guardrails**: `POST /api/v1/admin/reset-demo` is strictly gated by `GARAGEOS_ALLOW_DEMO_RESET=true` and `X-Admin-Token` authentication so production deployments cannot wipe operational data.

---

## 6. India-First Operational Design

- **Timezone**: All operational windows, shift timings, customer promises, and schedule displays use `Asia/Kolkata` (`IST`, UTC+05:30). Database timestamps store timezone-aware UTC (`TIMESTAMPTZ` in PostgreSQL; ISO-8601 UTC/IST normalized in SQLite) and serialize cleanly to `Asia/Kolkata`.
- **Currency**: All monetary amounts (labor rates, part unit prices, job estimates, SLA delay risk) are stored in **INR** (`NUMERIC(12, 2)`).
- **Vehicle & Customer Conventions**: Indian RTO registration numbers (`KA-01-MJ-4821`, `MH-12-DE-9043`), multi-brand Indian passenger & EV fleet (`Tata Nexon EV`, `Maruti Suzuki Baleno`, `Mahindra XUV700`, `Hyundai Creta`, etc.).
- **Bilingual Labels**: Domain entities and notification templates support English (`en`) and Hindi (`hi`) labels/messages.
- **Messaging Adapter Pattern**: Abstract `NotificationTransport` with `SimulationNotificationAdapter` active whenever WhatsApp Business API / SMS gateway credentials are unconfigured—recording full message payloads, recipients, language, and simulated delivery status in `audit_logs`/notification logs without fabricating external delivery.

---

## 7. Approval Policy Matrix

| Scenario / Proposed Change | Risk Classification | Policy Outcome |
|---|---|---|
| Minor time shift ($\le 15$ min), same bay & technician, zero customer promise breach | **Low** | Auto-commit permitted (if `workshop.auto_execute_low_risk = true`) |
| Reassigning bay of same compatible type, $\le 15$ min shift, no SLA breach | **Low** | Auto-commit permitted |
| Reassigning technician for an unstarted job, $\le 30$ min shift, no SLA breach | **Medium** | Requires Workshop Manager approval (configurable threshold) |
| Any customer promise delay $> 0$ min beyond `promised_at` (or buffer threshold) | **High** | **Mandatory** Workshop Manager approval + customer notification |
| Walk-in acceptance that displaces $\ge 2$ existing jobs or delays an existing promise | **High** | **Mandatory** Workshop Manager approval |
| Deferring a job to next business day | **Critical** | **Mandatory** Workshop Manager approval |
| In-progress job interruption / technician pull-off | **Critical** | Blocked from auto-execution; requires explicit Manager override |

---

## 8. Failure Cases & Mitigations

| Failure Mode | Detection | System Response |
|---|---|---|
| **LLM returns malformed JSON or hallucinated job/bay IDs** | Pydantic schema validation + DB entity existence check | Reject LLM output, retry once with error context; on second failure, mark event `needs_manual_triage` and notify manager without mutating schedule. |
| **CP-SAT solver times out or returns `INFEASIBLE`** | Solver status check (`OPTIMAL` / `FEASIBLE` vs `INFEASIBLE` / `MODEL_INVALID` / `UNKNOWN`) | Never commit partial/invalid assignments. Run minimal relaxation diagnostic (e.g., "Requires +1 bay-hour or deferring Job J10 to tomorrow") and escalate to manager. |
| **Stale schedule version at commit time** | `expected_version_id != workshop.active_schedule_version_id` or unique constraint violation | Abort transaction (`409 Conflict`), log conflict in `audit_logs`, re-run impact + solver on new active version. |
| **Duplicate webhook / double-click event submission** | Unique index `(workshop_id, idempotency_key)` on `disruption_events` | Return original event record (`200`/`409` idempotent response) without re-triggering solver or duplicate notifications. |
| **WhatsApp / SMS gateway unavailable or unconfigured** | Missing credentials or HTTP transport error | Automatically route to `SimulationNotificationAdapter` (when in sim mode) or mark notification `delivery_failed` for retry; never roll back a committed valid schedule due to messaging outage. |
| **Reported state diverges from planned state** | Background/API check comparing `planned_state` vs `reported_state` vs `verified_state` | Flag operational drift in workshop snapshot (`state_drift_detected`) and emit advisory/disruption event for reconciliation. |

---

## 9. Phased Implementation Plan

| Phase | Name | Scope & Deliverables | Exit Criteria |
|---|---|---|---|
| **Phase 0** *(Current)* | Product Foundation | Architecture, data model, optimization formulation, API contracts, phased plan, assumptions, repo structure | All `docs/*.md` and `README.md` reviewed; no premature app code |
| **Phase 1** | Operational Digital Twin & Persistence | SQLAlchemy 2.0 models (all 15 tables), Alembic migrations, deterministic Indian workshop seed (5 bays, 6 techs, 2 specialist skills, 10 jobs, 8 parts, dependencies, promises, feasible Schedule Version 1), FastAPI CRUD/read + normalized snapshot + guarded `reset-demo` endpoint, unit/integration tests | All DB constraint, seed determinism, hard-constraint validity, and API tests pass |
| **Phase 2** | Impact Graph & CP-SAT Solver Worker | NetworkX DAG impact tracer, OR-Tools CP-SAT solver with stability penalties & alternative generation, infeasibility diagnostics, scenario tests | Solver repairs all 4 core disruption types deterministically with zero hard-constraint violations |
| **Phase 3** | LangGraph Orchestration & Controlled Execution | LangGraph stateful graph, structured-output LLM parser/explainer, approval policy gate, version-checked atomic commit, WhatsApp/SMS simulation adapter, WebSocket broadcasts | End-to-end automated & approval-gated disruption workflows verified |
| **Phase 4** | Next.js Multi-Role Frontend | Dispatch Gantt board, Disruption Simulator & Trade-off Comparator, Approval Queue, Technician Bay View, Customer Status tracker, bilingual EN/HI toggle | Live WebSocket updates & full workflow operable from browser UI |
| **Phase 5** | Hardening & Evaluation | Scenario benchmark suite, load/latency profiling on realistic schedules, security/RBAC hardening, deployment runbook | All scenario suites green; deterministic audit replay verified |

---

## 10. Documented Assumptions

1. **Single-Workshop Active Scope (Multi-Tenant Ready)**: All tables include `workshop_id` foreign keys so multi-branch expansion requires no schema rewrite, while Phase 1–4 focus on one active workshop hub per demo/deployment.
2. **Database Portability**: PostgreSQL is the primary production database target; local development and automated test suites also support SQLite with `PRAGMA foreign_keys=ON` so developers can run without external DB daemons.
3. **Time Discretization**: Schedule planning operates on a 1-minute integer grid within an operational day (e.g., `08:30–19:30 IST`, 660 minutes) for exact CP-SAT interval modeling.
4. **Bay Capacity**: Each physical bay has capacity `1` vehicle at a time in v1. Multi-vehicle split bays would be modeled as distinct bay rows.
5. **Parts Inventory Model**: Parts are tracked by workshop-level `quantity_on_hand` and `reserved_quantity`. Expected inbound replenishment ETAs are modeled cleanly via disruption events or part ETA timestamps in Phase 2+.
6. **Authentication Scope**: Phase 1 protects destructive admin actions (`reset-demo`) via environment guard + `X-Admin-Token`; full role-based user auth (Manager / Technician / Customer) is deferred to Phase 3/4.
7. **LLM Credentials**: If no LLM API key is configured in local/CI environments, `backend/agents/` will provide a deterministic rule-based parser/template fallback for testing without fabricated external claims.

---

## 11. Test Scenarios Matrix (Planned Across Phases)

| Category | Test Scenario | Target Phase |
|---|---|---|
| **Unit** | Foreign keys, unique constraints, cascade rules, `planned`/`reported`/`verified` state separation | Phase 1 |
| **Unit** | Seed determinism across consecutive `reset-demo` runs | Phase 1 |
| **Unit** | Hard-constraint schedule validator on seeded Schedule Version 1 (8 constraints) | Phase 1 |
| **Integration** | Alembic upgrade/downgrade from empty DB + FastAPI CRUD & `/snapshot` accuracy | Phase 1 |
| **Integration** | `reset-demo` denied when disabled or missing/wrong `X-Admin-Token` | Phase 1 |
| **Scenario 1** | **Part Delay**: Crucial spare part delayed by 120 mins → dependent jobs shift; unaffected bays remain stable | Phase 2–3 |
| **Scenario 2** | **Specialist Technician Absent**: EV Diagnostics specialist calls in sick → eligible backup reassigned or minimal delay proposed for manager approval | Phase 2–3 |
| **Scenario 3** | **Customer No-Show**: Morning job no-shows → bay freed, waiting/pulled-forward jobs compress schedule safely | Phase 2–3 |
| **Scenario 4** | **Urgent Walk-In**: Priority walk-in vehicle arrives → inserted only if feasible without breaking frozen in-progress work or unapproved promises | Phase 2–3 |
| **Concurrency** | Two concurrent commits targeting the same `schedule_version_id` → second rejected with `409 Conflict` | Phase 3 |
