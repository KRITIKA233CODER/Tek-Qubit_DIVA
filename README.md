# GARAGEOS — Autonomous Workshop Appointment & Dispatch Orchestrator

> **Current Phase:** **Phase 4 — Manager Web Dashboard + Technician Mobile PWA + Real-Time System (Implemented)**
> Complete Next.js 15 frontend, Manager command centre, Technician mobile PWA, and live WebSocket event streams are connected to the FastAPI backend.

GARAGEOS is an **India-first Autonomous Appointment and Dispatch Orchestrator** for automobile workshops. When a spare part is delayed, a technician is absent, a customer is a no-show, or an urgent walk-in arrives, GARAGEOS repairs the schedule deterministically—tracing downstream dependencies, preserving in-progress work, protecting customer commitments, and minimizing disruption to unaffected bookings.

## Quickstart (Phase 1 Local Setup)

Using the project virtual environment (`.venv`):

```powershell
# 1. Run Alembic migrations
.\.venv\Scripts\alembic.exe upgrade head

# 2. Seed deterministic Indian workshop baseline
.\.venv\Scripts\python.exe -m database.seed

# 3. Start FastAPI backend
.\.venv\Scripts\uvicorn.exe backend.main:app --reload

# 4. Run Phase 1 test suite
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Core Differentiator

- **Operational Digital Twin**: Separates `planned_state`, `reported_state`, and `verified_state` across bays, technicians, jobs, parts, assignments, and customer promises, versioned via `schedule_versions`.
- **Dependency-Aware Impact Analysis**: Uses **NetworkX** to trace job-precedence DAGs and shared bay/technician contention chains.
- **Deterministic Schedule Repair**: Uses **Google OR-Tools CP-SAT** with explicit schedule stability penalties—**hard constraints are never traded away for soft objectives**.
- **Controlled Autonomy**: Uses **LangGraph** and schema-constrained LLMs to interpret unstructured English/Hinglish shop-floor messages and explain trade-offs. LLMs never invent schedules or commit unapproved SLA breaches.
- **India-First Design**: `Asia/Kolkata` (`IST`), `INR` (`₹`), Indian vehicle registration formats (`KA-01-MJ-4821`), English/Hindi (`en`/`hi`) labels, and WhatsApp/SMS adapters with a built-in simulation fallback.

---

## Repository Layout

```text
garageos/
├── frontend/          # Next.js + TypeScript + Tailwind + shadcn/ui (Phase 4)
├── backend/           # FastAPI + LangGraph + NetworkX + OR-Tools CP-SAT (Phase 1–3)
│   ├── api/
│   ├── agents/
│   ├── orchestration/
│   ├── events/
│   ├── impact/
│   ├── optimizer/
│   ├── execution/
│   ├── notifications/
│   └── schemas/
├── database/          # SQLAlchemy 2.0 models, Alembic migrations, deterministic seed (Phase 1)
│   ├── models/
│   ├── migrations/
│   └── seed/
├── tests/             # Unit, integration, and disruption scenario suites (Phase 1–5)
│   ├── unit/
│   ├── integration/
│   └── scenarios/
├── docs/              # Master architecture & contracts (Phase 0)
│   ├── architecture.md
│   ├── data-model.md
│   ├── optimization.md
│   └── api-contracts.md
└── README.md
```

---

## Documentation Index

- **[Frontend & Real-Time Experience](docs/frontend.md)**: Manager Command Centre, Technician Mobile PWA, WebSocket architecture, and screen guides.
- **[Multi-Agent Orchestration & Governance](docs/orchestration.md)**: LangGraph state graph, Autonomy levels (L1/L2/L3), human-in-the-loop approval gate, transactional execution, and rollback mechanics.
- **[Impact Analysis & CP-SAT Engine](docs/impact_and_optimisation.md)**: NetworkX ripple analysis, OR-Tools CP-SAT formulation, stability penalties, and candidate comparison.
- **[Event Intelligence Agent](docs/event_intelligence.md)**: Disruption message extraction, entity resolution, and deterministic validation.
- **[Architecture & Core Workflow](docs/architecture.md)**: Modular monolith design, safety invariants, approval policy matrix, and disruption scenarios.
- **[Data Model & Digital Twin](docs/data-model.md)**: All 15 relational tables, planned/reported/verified truth separation, and Indian workshop baseline.
- **[API & WebSocket Contracts](docs/api-contracts.md)**: REST endpoints, normalized workshop snapshot contract, and guarded reset-demo.

---

## Phased Implementation Plan

1. **Phase 0 — Product Foundation *(Complete)***: Master architecture, data model, CP-SAT formulation, API contracts, phased plan, and documented assumptions.
2. **Phase 1 — Operational Digital Twin & Persistence *(Complete)***: SQLAlchemy models (15 tables), Alembic migrations, deterministic Indian workshop seed (5 bays, 6 technicians, 2 specialist skill categories, 10 jobs, 8 parts, job dependencies, customer promises, feasible Schedule Version 1), FastAPI CRUD/read + normalized snapshot + guarded `reset-demo`, and tests for relationships, determinism, and hard-constraint validity.
3. **Phase 2 — Event Intelligence Agent *(Complete)***: Structured LLM message parsing, deterministic validation against live DB, entity resolution, duplicate detection, and event history tracking.
4. **Phase 3 — Multi-Agent Orchestration & Optimization Engine *(Complete)***: NetworkX ripple impact graph, OR-Tools CP-SAT minimal-disruption repair solver, LangGraph workflow coordinator, multi-level autonomy policy, transactional commit with optimistic version checks, compensating rollback, and simulation notification service.
5. **Phase 4 — Manager Web Dashboard & Technician Mobile PWA *(Complete)***: Next.js 15 + TypeScript + Tailwind CSS, 7 Manager command centre screens, 6 Technician mobile PWA screens, shared WebSocket real-time event pipeline, and role-based authentication.
6. **Phase 5 — Hardening & Evaluation**: End-to-end scenario stress tests, concurrency tests, and deployment runbooks.

---

## Key Assumptions

1. **Database Target**: PostgreSQL is the primary relational store; local dev/CI also supports SQLite with `PRAGMA foreign_keys=ON` for zero-dependency execution.
2. **Single Active Hub**: Schema includes `workshop_id` across all operational tables for multi-branch extensibility, while v1 operates on one active workshop hub per instance.
3. **1-Minute Time Grid**: Planning models operational hours (`08:30–19:30 IST`) on a 1-minute integer grid for exact CP-SAT interval scheduling.
4. **External Credentials**: Without WhatsApp/SMS or LLM API keys configured, GARAGEOS falls back to deterministic simulation adapters and logs payloads transparently rather than fabricating external delivery.
