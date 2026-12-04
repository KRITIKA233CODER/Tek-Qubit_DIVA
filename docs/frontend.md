# GARAGEOS Frontend & Real-Time Application Experience (Prompt 3)

GARAGEOS delivers a complete operational experience across two unified user interfaces powered by a single FastAPI + PostgreSQL backend and live WebSocket event stream:

1. **Manager Web Dashboard**: Automotive command centre for workshop dispatch managers, bay controllers, and administrators.
2. **Technician Mobile PWA**: Android-first installable progressive web app with high-contrast UI, 44px+ touch targets, and tactile job action controls.
3. **Continuous Real-Time System**: Bidirectional WebSockets streaming workshop state changes, disruption alerts, and recovery milestones.

---

## Architecture & Technology Stack

- **Framework**: Next.js 15 (App Router) + React 19 + TypeScript
- **Styling**: Tailwind CSS (Dark automotive command centre theme, slate-950 base)
- **Visualizations**: Recharts for operational status charts
- **Real-Time Layer**: Native WebSocket client (`useRealtime` hook) with auto-reconnection and event bus
- **PWA Capabilities**: Web App Manifest (`manifest.webmanifest`), mobile viewport optimization
- **Authentication & RBAC**: Role-based access control supporting Manager, Administrator, and Technician sessions, with zero-friction demo role switcher.

---

## Part A: Manager Web Dashboard Screens

| Screen | Route | Key Capabilities |
| :--- | :--- | :--- |
| **1. Overview Dashboard** | `/manager` | 7 live metric tiles (active jobs, technician availability, bay occupancy, delayed jobs, SLA risk count, pending approvals, active disruptions), Recharts job status distribution, recent disruption ledger, live WebSocket event stream. |
| **2. Live Dispatch Board** | `/manager/dispatch` | Primary manager interface. Horizontal Gantt time axis (08:30–19:30 IST), vertical bay or technician lanes, color-coded job blocks (by priority/state), slide-out inspector detailing parts readiness, technician skill match, and customer delivery SLA. |
| **3. Disruption Recovery Centre** | `/manager/disruptions` | Signature GARAGEOS screen. Quick scenario trigger buttons (Scenario 1: 90m part delay, Scenario 2: tech absence, Scenario 3: no-show, Scenario 4: EV walk-in) and raw message box. 8-stage LangGraph workflow tracker, NetworkX ripple DAG impact metrics, CP-SAT candidate plan comparison (Stability-Aware vs Standard), before-and-after assignment diff, Approve/Reject human-in-the-loop actions. |
| **4. Technicians** | `/manager/technicians` | Roster cards with shift windows, operational state badges, skill matrix displaying L1–L5 proficiency levels (trainee to expert), certification badges, EV/AT specialist filters. |
| **5. Jobs & Bays** | `/manager/jobs` | Searchable & filterable service queue. Detailed breakdown of job code, service title, vehicle registration (`KA-01-MJ-4821`), parts readiness flag, duration, INR cost, predicted ETA vs committed customer promise. Toggle to view all 5 workshop bays and lift capabilities. |
| **6. Parts & Disruptions** | `/manager/parts` | Inventory SKU table (stock on hand, reserved quantities, reorder warning thresholds, INR unit pricing). Chronological disruption log with extraction confidence scores and validation outcomes. |
| **7. Approvals & Audit** | `/manager/approvals` | Pending approval queue with trade-off cards, historical action log, immutable schedule versions timeline with solver stability scores, and guarded demo reset trigger. |

---

## Part B: Technician Mobile PWA Screens

| Screen | Route | Key Capabilities |
| :--- | :--- | :--- |
| **Login & Switcher** | `/` | Demo launchpad allowing one-click login as any workshop technician (e.g. Rajesh Kumar, Sunil Verma, Amit Sharma) or dispatch manager. |
| **1. My Day (Timetable)** | `/tech` | Shift timetable for current technician. Toggle between List View and Day Timeline View. Live status indicators: Upcoming, Ready, In Progress, Paused, Waiting for Part, Completed. Real-time re-sync on manager approval. |
| **2 & 3. Job Details & Actions** | `/tech/jobs/[jobId]` | Indian vehicle number plate badge (`IND KA-01-MJ-4821`), vehicle make/model, work instructions, safety protocols, parts checklist with stock flags. Tactile action buttons: **START JOB**, **PAUSE JOB** (with reason modal), **RESUME JOB**, **MARK COMPLETED**, **REQUEST PART**, **REPORT ISSUE**. All actions invoke backend endpoints and write audit logs. |
| **4. Report Disruption** | `/tech/report` | High-contrast touch picker for fast reporting: Part Missing, Part Delayed, Taking Longer, Hidden Defect, Equipment Failure. Delay presets (+15m, +30m, +45m, +60m), voice/text notes. Submits directly into Event Intelligence Agent and triggers recovery analysis. |
| **5. Notifications** | `/tech/notifications` | Real-time stream of schedule changes, bay reassignments, and parts arrivals with clear operational explanations. |
| **6. Profile & Language** | `/tech/profile` | Shift hours, certified skill matrix, one-click demo technician switcher, and English/Hindi language toggle (`en`/`hi`). |

---

## Part C: Real-Time Event Architecture

```
[FastAPI Backend] ──────► [WebSocket Endpoint: /ws/events] ──────► [Next.js useRealtime Client]
      ▲                                                                     │
      │ Mutations & Recovery Stages                                         ▼
      ├── job.started / job.paused / job.completed                Dispatches typed events
      ├── technician.issue_reported                               to active dashboard screens
      ├── disruption.created                                      and technician timetable
      ├── recovery.started / recovery.plan_generated
      ├── approval.required / recovery.executed
      └── schedule.updated / customer_eta.changed
```

- Automatic reconnection on disconnect (3-second backoff).
- Bidirectional heartbeat ping/pong keeping connections alive.
- All state changes are server-authoritative; no fictional optimistic updates bypass CP-SAT solver constraints.

---

## Running the Complete System

### 1. Start FastAPI Backend
```powershell
.\.venv\Scripts\uvicorn.exe backend.main:app --port 8000 --reload
```

### 2. Start Next.js Frontend
```powershell
Set-Location E:\garageos\frontend
npm run dev
```

Visit `http://localhost:3000` to launch the application.
