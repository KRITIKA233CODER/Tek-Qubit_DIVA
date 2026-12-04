# GARAGEOS Impact Analysis & Schedule Optimisation Engine (Phase 3 Specification)

## 1. System Overview

GARAGEOS automates workshop recovery when real-world disruptions strike automobile workshops:
1. **NetworkX Impact Analysis Engine (`backend/impact/engine.py`)**: Models workshop relationships as a directed causal graph, traversing dependencies and shared bay/technician contention chains to calculate the blast radius.
2. **OR-Tools CP-SAT Schedule Optimiser (`backend/optimizer/scheduler.py`)**: Mathematically solves constrained integer programming models to reassign bays, technicians, and time intervals.
3. **Plan Comparison Engine (`backend/api/routers/optimisation.py`)**: Computes two distinct recovery profiles side-by-side (`STANDARD` vs `STABILITY_AWARE`) and explains the exact trade-offs in structured JSON.

---

## 2. Hard Constraints (Strict & Inviolable)

Under no circumstance does the solver sacrifice hard constraints for soft objectives:
- **Technician Skill Qualification**: A technician must possess certified skill matching `job.required_skill_code` with `proficiency_level >= job.min_skill_level`.
- **Technician Shift Bounds**: A job cannot start before `shift_start` or finish after `shift_end` of the assigned technician.
- **Technician No-Overlap**: A technician can work on at most 1 vehicle job at any given minute (`model.AddNoOverlap(tech_intervals)`).
- **Bay No-Overlap**: Each bay has capacity 1 and can host at most 1 vehicle at any time (`model.AddNoOverlap(bay_intervals)`).
- **Bay Compatibility**: Assigned bay must match `job.required_bay_type` and support `job.job_type`.
- **Spare Part Arrival Timing**: A job requiring part $p$ cannot start before the part's verified ETA ($t_{\text{start}} \ge \text{ETA}_p$).
- **Job Dependency DAG Precedence**: For finish-to-start dependencies $(u \to v)$ with gap $g$, $t_{\text{start}}(v) \ge t_{\text{end}}(u) + g$.
- **In-Progress Work Protection**: Any job reported `in_progress` or `is_locked` has its start time, assigned bay, and assigned technician frozen.
- **Workshop Operational Hours**: All jobs must finish within workshop operating hours (`08:30 – 19:30 IST`).

---

## 3. Soft Objectives & Schedule Stability Budget

The objective minimizes a weighted composite function:

$$\text{Minimize} \quad Z = 10 \cdot \sum_{j} \text{Tardiness}(j) \cdot W_j + \text{StabilityPenalty} + \sum_{j} t_{\text{end}}(j)$$

Where:
- $\text{Tardiness}(j) = \max(0, t_{\text{end}}(j) - \text{PromisedAt}(j))$, scaled by customer tier (`priority`, `fleet`, `standard`) and job priority.
- **Schedule Stability Budget**: Penalizes churn to avoid thrashing unaffected bookings:
  $$\text{StabilityPenalty} = \sum_{j} \Big( \alpha \cdot \mathbb{I}[\text{tech changed}] + \beta \cdot \mathbb{I}[\text{bay changed}] + \gamma \cdot |t_{\text{start}} - t_{\text{start}}^{\text{prev}}| \Big)$$

### Optimisation Modes
- **Mode A (STANDARD)**: $\alpha = 20, \beta = 15, \gamma = 1.0$. Focuses on fast operational throughput with lower churn penalties.
- **Mode B (STABILITY_AWARE)**: $\alpha = 80, \beta = 50, \gamma = 3.0$. Heavily penalizes reassignments on unaffected jobs, keeping whiteboards and technician tablets stable.

---

## 4. API Endpoints

- `GET /api/v1/optimisation/impact/{event_id}`: Trace NetworkX causal impact for a validated event.
- `POST /api/v1/optimisation/compare`: Run OR-Tools CP-SAT in both modes and return structured side-by-side trade-off comparison.

### Example Request (`POST /api/v1/optimisation/compare`)

```json
{
  "event_id": "455e7e56-a321-4004-a514-24c409b3d407",
  "expand_scope_if_infeasible": true,
  "time_limit_seconds": 5.0
}
```

### Example Response Breakdown

```json
{
  "event_id": "...",
  "impact_report": {
    "event_type": "PART_DELAY",
    "directly_affected_jobs": ["JOB-002"],
    "downstream_affected_jobs": [],
    "directly_affected_bays": ["BAY-02"],
    "directly_affected_technicians": ["TECH-01"],
    "delayed_or_unavailable_parts": ["PRT-BRK-PAD"],
    "affected_customers": [...]
  },
  "plans": {
    "STANDARD": {
      "solver_status": "OPTIMAL",
      "objective_score": 1420.0,
      "stability_budget": {
        "total_technician_changes": 2,
        "total_bay_changes": 1,
        "total_start_time_movement_minutes": 150
      },
      "changed_assignments": [...],
      "unchanged_assignments": [...]
    },
    "STABILITY_AWARE": {
      "solver_status": "OPTIMAL",
      "objective_score": 1980.0,
      "stability_budget": {
        "total_technician_changes": 0,
        "total_bay_changes": 0,
        "total_start_time_movement_minutes": 90
      },
      "changed_assignments": [...],
      "unchanged_assignments": [...]
    }
  },
  "recommended_plan": "STABILITY_AWARE",
  "comparison_summary": "Standard Mode resulted in 3 changes with 0m delay. Stability-Aware Mode preserved 9 jobs with 0 resource shifts and 0m delay."
}
```

---

## 5. Completed Functionality & Current Limitations

### Completed Functionality
1. **NetworkX Live Graph**: Directed edges representing part requirements, job dependencies, and shared bay/technician schedule sequences.
2. **Deterministic Impact Report**: Direct & downstream affected jobs, bays, technicians, delayed parts, and impacted customers with SLA penalties in INR.
3. **OR-Tools CP-SAT Solver**: Solves real integer programming constraints and yields verifiable optimal/feasible assignments in milliseconds.
4. **Schedule Stability Budget**: Explicit churn penalty metric tracking technician reassignments, bay changes, and minute movements.
5. **Plan Comparison**: Generates and contrasts `STANDARD` vs `STABILITY_AWARE` modes.
6. **4 Reproducible Disruption Scenarios**:
   - Scenario 1: Brake pads delayed by 90 minutes.
   - Scenario 2: Specialist EV technician absence with backup allocation.
   - Scenario 3: Customer no-show releasing appointment slot.
   - Scenario 4: Urgent EV walk-in inserted without breaking committed promises.

### Current Limitations (Scheduled for Subsequent Phases)
- Multi-day lookahead scheduling (current solver optimizes within single operational date horizon `08:30–19:30 IST`).
- Autonomous commit policy & WhatsApp notification dispatch (handled by LangGraph orchestration in Phase 4).
