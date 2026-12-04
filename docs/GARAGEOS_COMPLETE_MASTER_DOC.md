# GARAGEOS — Complete Technical, Mathematical & Architectural Master Guide

> **Tagline:** *"Replan what must change. Preserve what must not."*  
> **Team DIVA:** Kritika & Anushka  
> **Target Domain:** India-first Autonomous Automobile Workshop Disruption Recovery Engine

---

## 1. The Origin Story & Core Philosophy

### The Real-World Problem on Indian Service Floors
At 08:30 AM in a multi-brand Indian workshop (e.g., Koramangala Hub, Bengaluru), a service advisor schedules **10 jobs across 5 specialist bays and 6 certified technicians**. Everything looks clean on paper—until reality strikes:
- A Bosch/RPM auto-parts van gets stuck in Silk Board traffic (`"Brake pads arriving 90 mins late at 12:45 IST"`).
- An EV High-Voltage lead reports sick.
- A customer doesn't show up, or an urgent safety walk-in arrives mid-morning.
- A rusted bolt causes a job to overrun by 35–45 minutes.

### How Workshops Solve This Today (Why It Fails)
1. **Manual Firefighting (20–30 minutes lost):** Dispatchers make 10 phone calls, shout across bays, and manually slide sticky notes or Excel cells—often missing downstream collisions or putting an unqualified mechanic on an EV/ADAS bay.
2. **Naive Greedy / Pure-LLM Approaches (What Generic Solutions Do):**
   - Pure LLMs **hallucinate** technician names, invent times, and break bay non-overlap rules.
   - Simple FIFO schedulers push the blocked job forward without reclaiming empty morning bay gaps (**wasting 90+ mins of bay capacity**) OR blindly reshuffle the entire workshop floor (**causing chaos/churn for unaffected bays and technicians**).

### How We Thought of GARAGEOS's Design Philosophy
We built GARAGEOS around **four non-negotiable engineering principles**:
1. **Zero Hallucination:** An LLM may *read* messy WhatsApp Hinglish/English text, but **never modifies schedules**. Every extracted word is verified by deterministic SQL queries against PostgreSQL/SQLite before entering the solver.
2. **Minimal-Change Stability ("Replan what must change. Preserve what must not."):** Unrelated bays stay **100% locked/preserved**. We optimize only the bounded causal ripple.
3. **Hard Mathematical Proof + Human-Friendly ML:** Google **OR-Tools CP-SAT** guarantees zero physical collisions, while our **2-Layer ML Scorer** protects human factors like **Technician Peace Time** and **Grace Time**.
4. **Closed-Loop Continuous Learning:** When a technician hits **Start Job** or logs an **Overrun**, the exact variance feeds back into a manager-governed **ML Retraining Queue**.

---

## 2. Full End-to-End Architecture & Tech Stack

```
┌───────────────────────────────────────────────────────────────────────────┐
│                         PRESENTATION LAYER                                │
│  • Next.js 15 + TypeScript + Tailwind + Framer Motion + Editorial Glass   │
│  • Interactive Prototype (/story & /workbench) + Bhaishaab Voice Bot      │
│  • Manager Command Centre (/manager, /dispatch, /disruptions, /approvals) │
└─────────────────────────────────┬─────────────────────────────────────────┘
                                  │ REST (/api/v1/*) + WebSocket (/ws/events)
┌─────────────────────────────────▼─────────────────────────────────────────┐
│                     LANGGRAPH MULTI-AGENT ORCHESTRATION                   │
│  1. Event Agent       : Webhook/NLP Word Extraction + SQL DB Validator    │
│  2. Impact Agent      : NetworkX Directed Dependency Graph (R(v_e))       │
│  3. Solver Agent      : 5-Stage Google OR-Tools CP-SAT + 2-Layer ML       │
│  4. Execution Agent   : Autonomy Gate, Atomic Version Commit, Retrain     │
└─────────────────────────────────┬─────────────────────────────────────────┘
                                  │ SQLAlchemy ORM (IST Asia/Kolkata)
┌─────────────────────────────────▼─────────────────────────────────────────┐
│                          DIGITAL TWIN DATABASE                            │
│  Workshops · Bays · Technicians · TechnicianSkills · Jobs · Parts         │
│  JobParts · JobDependencies · CustomerPromises · ScheduleVersions         │
│  Assignments · DisruptionEvents · AuditLogs                               │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Baseline Scenario Data ("Bengaluru Koramangala Hub")

Operating Window: **08:30 IST (`t = 0 min`) to 19:30 IST (`t = 660 min`)**. Prototype visual timeline runs **`08:30–16:30 IST (480 min)`**.

| Bay | Specialization | Job | Vehicle & Owner | Tech Assigned | Slot (IST) | Duration + Peace Buffer | Customer SLA |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **BAY-01** | Express General | `JOB-001` | Creta SX `KA-05-NB-1192` (**Rohan Kulkarni**) | **Amit Verma** (`TECH-05`) | `08:30–09:45` | `75m` + `15m` | `10:15` (*In Progress Locked*) |
| **BAY-02** | Brakes & Susp. | `JOB-002` | Baleno `KA-01-MJ-4821` (**Ananya Deshmukh**) | **Rajesh Nair** (`TECH-01`) | `09:00–10:30` | `90m` + `15m` | `11:00` (*Priority Tier*) |
| **BAY-02** | Brakes & Susp. | `JOB-003` | XUV700 `KA-03-HT-7740` (**Deepika Rao**) | **Rajesh Nair** (`TECH-01`) | `10:45–12:00` | `75m` + `15m` | `12:30` (*Fleet Tier*) |
| **BAY-02** | Brakes & Susp. | `JOB-007` | City e:HEV `KA-51-AB-6104` (**Kavita Sharma**) | **Karthik Reddy** (`TECH-06`) | `12:30–14:00` | `90m` + `15m` | `14:30` (*Standard Tier*) |
| **BAY-03** | Heavy Drivetrain | `JOB-004` | Innova `KA-02-MC-8834` (**Meenakshi S.**) | **Suresh Gowda** (`TECH-02`) | `08:45–11:15` | `150m` + `20m` | `11:45` (*In Progress Locked*) |
| **BAY-04** | EV High-Voltage | `JOB-005` | Nexon EV `KA-01-EV-2026` (**Siddharth Iyer**) | **Vikram Sharma** (`TECH-03`) | `09:00–10:30` | `90m` + `15m` | `11:00` (*Priority Tier*) |
| **BAY-05** | ADAS Calibration | `JOB-006` | Seltos `KA-04-ZK-3319` (**Arjun Kapoor**) | **Priya Menon** (`TECH-04`) | `09:30–11:15` | `105m` + `15m` | `11:45` (*Standard Tier*) |

### Why This Baseline Schedule Is Already Efficient
- **Equipment & Certification Alignment:** Every job sits exclusively in a bay matching `job.required_bay_type` with a technician meeting `skill_level >= min_skill_level`.
- **Protected Technician Peace Buffers (`15–20m`):** Rather than packing slots 0 minutes apart (which collapses on the first tight bolt), every job is followed by a buffer absorbing tool reset, bay handoff, and fatigue recovery.

---

## 4. Stage-by-Stage Technical Pipeline & Exact Formulas

### Stage A — Inbound Message & Word-by-Word Validation (`backend/agents/event_extractor.py`, `backend/events/validator.py`)

**Raw Inbound Payload (`POST /api/v1/webhooks/whatsapp`, `08:42:18 IST`):**
> `"Brake pads PRT-BRK-PAD for KA-01-MJ-4821 arriving 90 mins late at 12:45 IST."`

| Token Phrase | Token Class | Extracted Field | SQL Verification Query | Matched DB Truth |
| :--- | :--- | :--- | :--- | :--- |
| `"Brake pads"` | `PART_PHRASE` | `event_type` | `SELECT id FROM parts WHERE name ILIKE '%Brake Pad%'` | `PART_DELAY` (`prt_02`) |
| `"PRT-BRK-PAD"` | `SKU_IDENTIFIER` | `part_sku` | `SELECT sku, qty_on_hand FROM parts WHERE sku='PRT-BRK-PAD'` | `qty_on_hand = 0`, `job_parts → JOB-002` |
| `"KA-01-MJ-4821"` | `VEHICLE_REG` | `vehicle_reg` | `SELECT id, job_code FROM jobs JOIN vehicles ...` | `JOB-002` (Baleno Alpha) |
| `"90 mins late"` | `DURATION_DELTA` | `delay_minutes` | `CHECK delay_minutes > 0 AND <= 600` | `+90 min` |
| `"12:45 IST"` | `TIMESTAMP_IST` | `effective_time` | `CHECK '12:45' BETWEEN open_time AND close_time` | Offset $R_p = (12:45 - 08:30) = 255\text{ min}$ |

Validation outputs one of three deterministic verdicts: `ACCEPTED`, `NEEDS_CONFIRMATION` (e.g., duplicate/ambiguous name collision), or `REJECTED` (unknown SKU/vehicle, past timestamp, duplicate SHA-256 fingerprint).

---

### Stage B — NetworkX Directed Ripple Graph (`backend/impact/engine.py`)

We construct a live directed multigraph $G = (V, E)$ from real relational foreign keys (`JobPart`, `JobDependency`, `shared_bay_sequence`, `shared_tech_sequence`, `CustomerPromise`)—never invented by an LLM.

#### Ripple Set Equation
$$R(v_e) = R_{\text{direct}} \cup R_{\text{downstream}}$$

- **$R_{\text{direct}}$ (Immediate Blockage):** Part `PRT-BRK-PAD` $\to$ `JOB-002` $\to$ `BAY-02` & `TECH-01 Rajesh Nair` (idle `09:00–10:30`).
- **$R_{\text{downstream}}$ (BFS Causal Cascade):** Shared-bay sequence on `BAY-02` hits `JOB-003` & `JOB-007` (moving `JOB-002` to `12:45` directly collides with `JOB-007` scheduled at `12:30–14:00`) $\to$ threatens Customer Promises `CUST-01` (`Ananya`, `11:00`) and `CUST-07` (`Kavita`, `14:30`).
- **Scope Isolation Guarantee:** Every node outside $R(v_e)$ (`BAY-01`, `BAY-03`, `BAY-04`, `BAY-05`) is marked **PRESERVED** untouched.

---

### Stage C — The 5-Stage Hybrid Solver (`backend/optimizer/scheduler.py` + Multi-Layer ML)

#### Stage 1: Ripple Mapping
Fixes ripple depth ($d = 4$) and affected node count ($|R(v_e)| = 3\text{ direct} + 2\text{ downstream}$).

#### Stage 2: Affected-Scope Identification & Expansion
1. **Isolated Attempt ($J_{\text{scope}} = J_A = \{\text{JOB-002}\}$):** Proven **INFEASIBLE** because shifting `JOB-002` to `12:45–14:15` overlaps `JOB-007` (`12:30–14:00`) on `BAY-02`.
2. **Bounded Expansion:**
   $$J_{\text{scope}} \leftarrow J_{\text{scope}} \cup J_{\text{additional}} = \{\text{JOB-002}, \text{JOB-003}, \text{JOB-007}\}$$
3. **Frozen Set:** $J_{\text{frozen}} = J \setminus J_{\text{scope}} = \{\text{JOB-001}, \text{JOB-004}, \text{JOB-005}, \text{JOB-006}\}$ remain locked.

#### Stage 3: Dual-Resource Slot Optimisation (Google OR-Tools CP-SAT + 2-Layer ML)

##### Part 3.1 — Exact OR-Tools CP-SAT Constraint Program (`backend/optimizer/scheduler.py`)
For each job $j \in J_{\text{scope}}$ with duration $d_j$ and operational horizon $H = 660\text{ min}$:

- **Decision Variables:**
  - Integer start & end minute: $s_j \in [E_j, H - d_j]$, $e_j \in [E_j + d_j, H]$
  - Optional interval assignment booleans: $x_{jb} \in \{0,1\}$ (compatible bays), $y_{jt} \in \{0,1\}$ (certified technicians)
- **Hard Constraints (Cannot Be Violated):**
  1. **Duration Identity:** $e_j = s_j + d_j$
  2. **Single Resource Allocation:** $\sum_{b \in B_j} x_{jb} = 1$ and $\sum_{t \in T_j} y_{jt} = 1$
  3. **Part Readiness Gate:** $s_j \ge R_p$ where $R_{\text{PRT-BRK-PAD}} = 255\text{ min}$ (`12:45 IST`) for `JOB-002`
  4. **Bay & Technician Non-Overlap:** `model.AddNoOverlap(bay_intervals[b])` and `model.AddNoOverlap(tech_intervals[t])`
  5. **Skill & Bay-Type Compatibility:** $b.\text{bay\_type} = j.\text{required\_bay\_type}$ and $\text{SkillLevel}(t, j.\text{skill}) \ge j.\text{min\_skill\_level}$ (`L4 >= L3`)
  6. **In-Progress Lock:** If `job.reported_state == 'in_progress'` (`JOB-001`, `JOB-004`), $s_j = s_j^{\text{prev}}$ (strictly frozen)
  7. **Precedence Dependencies:** $s_{\text{succ}} \ge e_{\text{pred}} + \text{min\_gap}$
- **CP-SAT Global Objective Function (`scheduler.py` L348–352):**
  $$\min \; 10 \sum_{j} W_{\text{tier},j} \cdot \max(0, e_j - \text{Promised}_j) + \sum_{j} \left(\alpha c_j^T + \beta c_j^B + \gamma |s_j - s_j^{\text{prev}}|\right) + \sum_j e_j$$
  - Customer Tier Weights: `priority = 25`, `fleet = 20`, `standard = 10` ($\times 2$ if `critical`).
  - Stability Modes:
    - `STANDARD`: $\alpha = 20,\; \beta = 15,\; \gamma = 1$
    - `STABILITY_AWARE`: $\alpha = 80,\; \beta = 50,\; \gamma = 3$ *(Prototype Case 01 uses $\gamma = 1$ per-min weight)*

##### Part 3.2 — Why We Created Our Custom 2-Layer ML Scorer
OR-Tools proves *physical feasibility*, but a workshop floor has human realities CP-SAT alone doesn't capture:
- **Layer 1 (Duration & Variance Predictor):** Predicts real job duration $d_j$ & **Grace Time** cushion based on vehicle age/mileage (`>45k km SUV` corrosion risk) and historical overrun drift.
- **Layer 2 (Human-Centric Assignment Scorer):** Quantifies **Technician Peace Time** (15m mental/tool reset buffer), **Idle Gap**, **Overtime Risk**, and **Workload Imbalance**:

$$\text{Score}_{jt} = a_1 \cdot \text{SkillFit}_{jt} - a_2 \cdot \text{IdleGap}_{jt} - a_3 \cdot \text{OvertimeRisk}_{jt} - a_4 \cdot \text{WorkloadImbalance}_t$$

Where our calibrated production weights are:
$$a_1 = 100,\quad a_2 = 0.8,\quad a_3 = 30,\quad a_4 = 15$$

> **Why these weights?** Every minute of wasted bay/tech `IdleGap` costs `-0.8` points (`90m` gap = `-72 pts` penalty!), heavily outranking minor imbalance so the optimizer aggressively seeks **gap-filling schedules** without breaking `SkillFit`.

##### Exact Calculated Comparison Across All 3 Candidate Cases (Case 01: Part Delay)

| Metric / Variable | Case A (Case 1 · Naive Push) | **Case B (Case 2 · Gap-Fill Optimal)** | Case C (Case 3 · Cross-Bay Spill) |
| :--- | :--- | :--- | :--- |
| **Action Taken** | Leaves morning `09:00–10:45` empty; pushes `J2` $\to$ `12:45`, `J7` $\to$ `14:30` | Pulls `J3` $\to$ `09:00`, `J7` $\to$ `10:30`; `J2` starts `12:45` on same bay/tech | Moves `J7` to `BAY-01` & switches tech to Rajesh |
| `SkillFit` ($a_1=100$) | `0.96` (`+96.0`) | `0.96` (`+96.0`) | `0.94` (`+94.0`) |
| `IdleGap` ($a_2=0.8$) | `90 min` (`-72.0`) | **`15 min` (`-12.0`)** | `30 min` (`-24.0`) |
| `OvertimeRisk` ($a_3=30$) | `0.28` (`-8.4`) | **`0.06` (`-1.8`)** | `0.18` (`-5.4`) |
| `WorkloadImbalance` ($a_4=15$) | `0.35` (`-5.25`) | **`0.16` (`-2.4`)** | `0.17` (`-2.55`) |
| **ML Composite Score** | **10.35 &rarr; `10.4`** (*Poor*) | **`79.8` pts** (*Winner*) | **62.05 &rarr; `62.1`** (*Medium*) |
| **Peace Time / Grace Time** | `0m` / `5m` | **`15m` / `15m`** | `10m` / `10m` |
| **Kavita `JOB-007` (`14:30` SLA)** | **BREACH (`16:00`, +90m)** | **EARLY (`12:00`, 2.5h before SLA ✓)** | On-time (`12:30`) |
| **Why Not / Optimal?** | Wastes 90m bay & breaks SLA | **Pareto Optimal across delay, churn & ML** | Unnecessary `BAY-01` & tech switch |

#### Stage 4: Schedule Stability & Churn Control Formula
$$S = \sum_{j \in J} \left(\alpha c_j^T + \beta c_j^B + \gamma |s'_j - s_j|\right)$$

With $\alpha = 80$ (Technician Switch), $\beta = 50$ (Bay Switch), $\gamma = 1$ (per minute shifted):

- **Case B (Optimal) Job-by-Job Churn Calculation:**
  - `JOB-003` (`10:45→09:00`): $c^T=0, c^B=0, \Delta s = 105\text{m} \implies 105$
  - `JOB-007` (`12:30→10:30`): $c^T=0, c^B=0, \Delta s = 120\text{m} \implies 120$
  - `JOB-002` (`09:00→12:45`): $c^T=0, c^B=0, \Delta s = 225\text{m} \implies 225$
  - Unaffected jobs (`J1, J4, J5, J6`): $0$
  - **Total Churn Penalty $S$ = `450`** | **Stability Score = `91.2%`** (vs Case C's `685` churn / `71.0%` stability because Case C incurs $\alpha + \beta = 130$ switch tax!).

#### Stage 5: Customer-Promise-Aware Governance Gate
Compares **Predicted ETA** vs **Committed ETA**:
- `JOB-003` (**Deepika Rao**): Committed `12:30` $\to$ Recovered `10:15` (**2h 15m Early**)
- `JOB-007` (**Kavita Sharma**): Committed `14:30` $\to$ Recovered `12:00` (**SLA Breach Prevented**)
- `JOB-002` (**Ananya Deshmukh**, Priority): Committed `11:00` $\to$ Recovered `14:15` (exceeds `15m` Grace Window $\implies$ pauses at **Manager Approval Gate** and prepares transparent WhatsApp renegotiation notice).

---

## 5. What Technicians Can Do & How Start-Time Auditing Works

Once Manager approves **Schedule v2**, `ExecutionGovernanceEngine` commits an immutable `ScheduleVersion` row (`v1 → v2`), logs an `AuditLog`, and pushes the **exact ordered work queue** to the assigned technician (`TECH-01 Rajesh Nair`: `#1 JOB-003 09:00–10:15`, `#2 JOB-002 12:45–14:15`):

1. **View Ordered Chronological Queue:** Exact Bay, Vehicle Registration, Part Readiness (`IN_STOCK` vs `WAITING`), and Customer ETA.
2. **Start-Time Audit (`Start On-Time` vs `Start +10m Late`):**
   - Captures exact `actual_start_at` and computes **Start Variance** ($\Delta_{\text{start}} = t_{\text{actual\_start}} - t_{\text{planned\_start}}$).
   - Continuously updates **Elapsed vs Planned Duration** and **Projected Finish Time** (`actual_start + max(duration, elapsed)`), appending immutable records into the **Start-Time Audit Ledger**.
3. **Pause / Resume / Complete Actions:** Tracks bay pause time and verifies completion checkpoints.
4. **Simulate / Report Overrun (`+35m`):**
   - If a seized caliper bolt extends `JOB-003` from `75m` to `110m` (ending `10:50` instead of `10:15`):
     - **Instant Downstream Recalculation (`Schedule v3`):** Automatically shifts downstream `JOB-007` (`10:30→11:05`, `+35m`) so the `15m Peace Buffer` stays intact, and adjusts `JOB-002` by `+5m` (`12:45→12:50`) cleanly inside the gap without breaking SLAs.

---

## 6. How Closed-Loop ML Retraining Works

When a technician finishes past the assigned duration (`actual > planned`), GARAGEOS never blindly overwrites model weights—it runs a **governed supervised retraining pipeline**:

1. **Variance Capture:** Records feature vector `[XUV700, 48k_km, monsoon_rust=1, bay=BAY-02, tech=TECH-01]`, `Planned = 75m`, `Actual = 110m`, `Delta = +35m`.
2. **Drift Detection:** Flags `+18.4%` tail-duration variance for SUV suspension jobs above `45,000 km`.
3. **Manager-Governed Queue (`Pending Manager Approval`):** Prevents noisy/one-off outliers (e.g., power outage) from poisoning the model.
4. **Commit on Approval (`Approve Retrain Sample`):** Commits validated sample `#ML-RT-408` to update **Layer-1 Duration & Corrosion Delay Predictor (`v2.3 → v2.4`)**, improving future `d_j` predictions and Peace/Grace buffer calibration.

---

## 7. Operational Efficiency & Business Impact

| Dimension | Traditional Workshop | GARAGEOS (Team DIVA) |
| :--- | :--- | :--- |
| **Re-scheduling Speed** | 20–30 min manual phone calls | **< 5 seconds** mathematically solved |
| **Bay Idle Loss (90m Delay)** | ~90 min lost per bay disruption | **−35% to −83% bay idle reduction** (gap-filled) |
| **Unrelated Floor Disruption** | High confusion across floor | **91.2% Stability Score** (other bays locked) |
| **Priority Customer SLA Loss** | Silent late surprises & churn | **Proactive breach prevention & WhatsApp ETA sync** |
| **Deployability & Cost** | Expensive proprietary hardware | **100% Web + existing WhatsApp** (Zero hardware capex) |

---

## 8. Bhaishaab — Built-in Hinglish Voice Assistant (`/story`)
- **Zero API Keys Required:** Runs 100% client-side using Web Speech API (`SpeechRecognition lang="hi-IN"` + chunked `window.speechSynthesis` in `hi-IN`/`en-IN`).
- **Floating Draggable Robot Companion:** Automatically positions cleanly around the screen (sliding bottom-left during Acts 4–5 so it never obscures the Technician phone view) with live synchronized chunk-highlighted transcripts and a `< 2-minute` one-go presenter pitch mode.
