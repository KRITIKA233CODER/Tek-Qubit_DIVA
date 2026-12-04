# GARAGEOS — Impact Graph & Schedule Optimization Specification

> **Status:** Phase 0 Architecture Specification. NetworkX impact analysis and OR-Tools CP-SAT solver are scheduled for Phase 2 (`backend/impact/` and `backend/optimizer/`). Phase 1 implements the deterministic schedule validator for these exact hard constraints.

---

## 1. Design Philosophy

GARAGEOS separates **causal ripple discovery** (NetworkX) from **constrained combinatorial repair** (OR-Tools CP-SAT):
- **LLMs never compute schedules.** LLMs may only normalize unstructured messages into typed disruption events and narrate solver-computed metrics.
- **Hard constraints are non-negotiable.** No soft penalty (priority, cost, or SLA bonus) can ever justify double-booking a bay, assigning an unqualified technician, or starting a job before required spare parts arrive.
- **Stability first.** When repairing a schedule after a disruption, changing an unaffected appointment incurs an explicit displacement cost so the workshop doesn't thrash.

---

## 2. Time Discretization & Domain Inputs

Let the workshop operating day (e.g., `08:30–19:30 IST`) be mapped to integer minutes $t \in [0, H]$ where $t = 0$ corresponds to `workshop.open_time` and $H$ corresponds to `workshop.close_time` (e.g., $H = 660$ minutes).

- **Jobs**: $j \in J$, each with duration $d_j \in \mathbb{Z}_{>0}$, required skill $(s_j, \ell^{\min}_j)$, compatible bay set $B_j \subseteq B$, earliest start $e_j$ (derived from check-in, part ETA, or walk-in arrival time), priority weight $w^{\text{prio}}_j$, and customer promise deadline $P_j$ (with INR penalty weight $w^{\text{sla}}_j$).
- **Technicians**: $k \in K$, each with shift window $[\sigma^{\text{start}}_k, \sigma^{\text{end}}_k]$ (filtered to active/present technicians) and skill proficiency $\text{prof}(k, s)$.
- **Bays**: $b \in B$, each active bay having capacity $1$ and supported job types.
- **Dependencies**: Directed acyclic graph $G = (J, E)$ where $(u, v) \in E$ carries `min_gap_min` $g_{uv} \ge 0$.
- **Parts**: $p \in P_{\text{parts}}$, each with available stock $Q_p$, expected arrival time $\tau^{\text{arr}}_p$, and requirement $r_{jp}$.
- **Baseline Schedule**: Previous active assignment $(\hat{t}^{\text{start}}_j, \hat{t}^{\text{end}}_j, \hat{b}_j, \hat{k}_j)$ from `active_schedule_version_id`.

---

## 3. NetworkX Dependency & Resource Impact Graph (`backend/impact/`)

Before invoking the CP-SAT solver, `backend/impact/` constructs a directed multigraph combining:
1. **Job Precedence Edges**: $(u \to v)$ from `job_dependencies`.
2. **Resource Contention Chains**: Sequential assignments on the same `bay_id` or `technician_id` in the active schedule version.
3. **Part Allocation Links**: $(p \to j)$ from `job_parts`.

### Impact Calculation Output (`ImpactReport`)
Given a validated `DisruptionEvent`:
- **Directly Affected Jobs**: Jobs matching the delayed part, absent technician, no-show customer, faulty bay, or new walk-in.
- **Downstream Cascade**: Breadth-first traversal (`nx.descendants`) over precedence + shared-resource chains to bound the blast radius.
- **Promise Exposure**: Count of `customer_promises` pushed past `promised_at` and total `sla_penalty_inr` at risk.
- **In-Progress Guard**: Flags any affected job whose `verified_state` or confirmed `reported_state` is `in_progress` or `completed` so the solver treats it as immutable (or escalates if the disruption directly hits an in-progress resource).

---

## 4. OR-Tools CP-SAT Mathematical Formulation (`backend/optimizer/`)

### 4.1 Decision Variables
For each schedulable job $j \in J$:
- **Presence variable** $x_j \in \{0, 1\}$:
  - $x_j = 1$ mandatory for all committed non-cancelled existing jobs (unless a `defer_allowed` policy flag permits deferral).
  - $x_j \in \{0, 1\}$ optional for newly arrived `walk_in` jobs (allows solver to decline/defer walk-in if fitting it violates hard constraints).
- **Start / End integer variables**:
  $$\text{start}_j \in [e_j, H - d_j], \quad \text{end}_j = \text{start}_j + d_j$$
- **Bay-assignment interval variables**:
  For each compatible bay $b \in B_j$:
  - Boolean $y_{jb} \in \{0, 1\}$
  - Optional interval $\text{I}^{\text{bay}}_{jb} = \text{NewOptionalIntervalVar}(\text{start}_j, d_j, \text{end}_j, y_{jb})$
- **Technician-assignment interval variables**:
  For each qualified, available technician $k \in K_j = \{k \in K \mid \text{prof}(k, s_j) \ge \ell^{\min}_j \text{ and } k \text{ active}\}$:
  - Boolean $z_{jk} \in \{0, 1\}$
  - Optional interval $\text{I}^{\text{tech}}_{jk} = \text{NewOptionalIntervalVar}(\text{start}_j, d_j, \text{end}_j, z_{jk})$

### 4.2 Hard Constraints (Strict — Never Relaxed)

1. **Exact Assignment Cardinality**:
   $$\sum_{b \in B_j} y_{jb} = x_j, \qquad \sum_{k \in K_j} z_{jk} = x_j \qquad \forall j \in J$$
2. **Bay No-Overlap**:
   $$\text{AddNoOverlap}\left(\{\text{I}^{\text{bay}}_{jb} \mid j \in J,\ b \in B_j\}\right) \qquad \forall b \in B$$
3. **Technician No-Overlap**:
   $$\text{AddNoOverlap}\left(\{\text{I}^{\text{tech}}_{jk} \mid j \in J,\ k \in K_j\}\right) \qquad \forall k \in K$$
4. **Technician Shift & Workshop Operating Bounds**:
   $$y_{jb} = 1 \implies 0 \le \text{start}_j \text{ and } \text{end}_j \le H$$
   $$z_{jk} = 1 \implies \sigma^{\text{start}}_k \le \text{start}_j \text{ and } \text{end}_j \le \sigma^{\text{end}}_k$$
5. **Job Dependency DAG Precedence**:
   For every hard dependency $(u, v) \in E$:
   $$(x_u = 1 \land x_v = 1) \implies \text{end}_u + g_{uv} \le \text{start}_v$$
   And if $u$ is deferred ($x_u = 0$), successor $v$ must also be deferred ($x_v \le x_u$).
6. **Part Availability & Inbound ETA Gating**:
   - **Time gating**: $\text{start}_j \ge \max_{p : r_{jp} > 0} \tau^{\text{arr}}_p$
   - **Inventory conservation** (for scheduled jobs):
     $$\sum_{j \in J} r_{jp} \cdot x_j \le Q_p \qquad \forall p \in P_{\text{parts}}$$
7. **In-Progress & Locked Work Freeze**:
   For every job $j$ with `reported_state == "in_progress"` or `verified_state in {"verified_in_bay", "verified_qc_passed", "verified_completed"}` or `assignment.is_locked == True`:
   $$x_j = 1,\quad \text{start}_j = \hat{t}^{\text{start}}_j,\quad y_{j\hat{b}_j} = 1,\quad z_{j\hat{k}_j} = 1$$

### 4.3 Soft Objectives & Explicit Schedule Stability Penalties

The solver minimizes a weighted composite objective $Z$:

$$Z = \alpha_1 \sum_{j \in J} w^{\text{sla}}_j \cdot T_j + \alpha_2 \sum_{j \in J_{\text{existing}}} \text{StabilityPenalty}(j) + \alpha_3 \sum_{j \in J_{\text{walkin}}} w^{\text{defer}}_j (1 - x_j) + \alpha_4 \sum_{j \in J} w^{\text{prio}}_j \cdot \text{end}_j$$

Where:
- **Customer Promise Tardiness** $T_j = \max(0, \text{end}_j - P_j)$ penalizes breaching `customer_promises.promised_at`, scaled by customer tier & `sla_penalty_inr`.
- **Schedule Stability Penalty** discourages unnecessary churn on unaffected jobs:
  $$\text{StabilityPenalty}(j) = \lambda_{\text{time}} \cdot |\text{start}_j - \hat{t}^{\text{start}}_j| + \lambda_{\text{tech}} \cdot \mathbb{1}[z_{j\hat{k}_j} = 0] + \lambda_{\text{bay}} \cdot \mathbb{1}[y_{j\hat{b}_j} = 0]$$
  with typical hierarchy $\alpha_1 > \alpha_2 > \alpha_3 > \alpha_4$ (configurable per alternative mode).

---

## 5. Alternative Schedule Generation & Comparison

For every disruption, `backend/optimizer/` can evaluate up to 3 policy profiles so the manager (or policy engine) sees concrete trade-offs:
1. **Minimal-Disruption Repair** (high $\lambda_{\text{time}}, \lambda_{\text{tech}}, \lambda_{\text{bay}}$): Keeps maximum number of appointments untouched.
2. **SLA-First Repair** (high $\alpha_1$): Prioritizes meeting high-value customer promises even if it swaps bays/technicians on flexible bookings.
3. **Walk-In / Deferral Option** (when walk-in or capacity shortfall occurs): Shows impact of accepting vs deferring the optional job.

Each candidate returns deterministic comparison metrics:
- `jobs_moved_count`, `technicians_reassigned_count`, `bays_reassigned_count`
- `total_tardiness_min`, `promises_breached_count`, `sla_penalty_at_risk_inr`
- `total_displacement_min`, `stability_score` (`0..100`)

---

## 6. Infeasibility & Timeout Handling

- Solver runs in an isolated worker/process with a strict wall-clock budget (e.g., 5 seconds per solve profile).
- If status is `INFEASIBLE`:
  - **Never** relax hard constraints silently.
  - Run a lightweight diagnostic pass (testing single-job deferral or overtime window extension in diagnostic mode only) to emit actionable root-cause explanations (e.g., *"Cannot complete JOB-007 within Tech Priya Menon's 09:30–18:30 shift after 120-min part delay; deferring JOB-007 or extending shift by 45 min restores feasibility"*).
- If status is `UNKNOWN` (timeout without feasible solution): escalate event to `needs_manual_triage`.
