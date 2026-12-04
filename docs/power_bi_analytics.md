# GARAGEOS Power BI Analytics & Operational Intelligence Layer

This document details the architecture, star schema data model, DAX measures, report page wireframes, and setup procedures for the **GARAGEOS Power BI Analytics Application**.

---

## 1. Architectural Separation

Power BI serves as a dedicated historical analytics and intelligence engine, strictly decoupled from the live operational transactional database:

```
[Operational PostgreSQL / SQLite] ──► [Analytical Views: schema_postgres.sql] ──► [Power BI DirectQuery / Import]
        ▲                                                │                                         │
        │ Live Workshop Mutations                        │ Non-blocking queries                    ▼
  (FastAPI Backend)                                      ▼                               4 Dedicated Report Pages:
  - Jobs, Bays, Technicians                     [FastAPI Analytics Endpoints]             1. Workshop Performance
  - CP-SAT Optimization Runs                    - /api/v1/analytics/kpis/summary          2. Disruption Intelligence
  - Disruption Events & Audit                   - /api/v1/analytics/facts/*               3. AI Optimization Performance
                                                - /api/v1/analytics/dimensions/*          4. Technician Productivity
```

---

## 2. Star Schema Data Model

The data model is organized into a clean star schema with 7 fact tables and 9 dimension tables:

```
                        ┌──────────────┐
                        │   DimDate    │
                        └──────┬───────┘
                               │ 1:*
                               ▼
┌──────────────┐ 1:*    ┌──────────────────────────┐    1:* ┌──────────────┐
│  DimJobType  ├───────►│         FactJobs         │◄───────┤ DimWorkshop  │
└──────────────┘        └──────────────────────────┘        └──────┬───────┘
                               │ 1:*                               │ 1:*
                               ▼                                   ▼
┌──────────────┐ 1:*    ┌──────────────────────────┐    1:* ┌──────────────┐
│    DimBay    ├───────►│ FactScheduleAssignments  │◄───────┤DimTechnician │
└──────────────┘        └──────────────────────────┘        └──────┬───────┘
                                                                   │ 1:*
┌──────────────────┐ 1:*┌──────────────────────────┐               ▼
│DimDisruptionType ├───►│      FactDisruptions     │        ┌──────────────┐
└──────────────────┘    └──────────────────────────┘        │FactTechnician│
                                                            │   Activity   │
┌──────────────┐ 1:*    ┌──────────────────────────┐        └──────────────┘
│   DimPart    ├───────►│     FactPartsDelays      │
└──────────────┘        └──────────────────────────┘

                        ┌──────────────────────────┐
                        │   FactOptimisationRuns   │
                        └──────────────────────────┘

                        ┌──────────────────────────┐
                        │ FactCustomerCommitments  │
                        └──────────────────────────┘
```

### Table Relationships & Cardinalities
- `FactJobs[job_type_key]` $\to$ `DimJobType[job_type_key]` (Many-to-One, Single Filter)
- `FactJobs[workshop_key]` $\to$ `DimWorkshop[workshop_key]` (Many-to-One, Single Filter)
- `FactScheduleAssignments[bay_key]` $\to$ `DimBay[bay_key]` (Many-to-One, Single Filter)
- `FactScheduleAssignments[technician_key]` $\to$ `DimTechnician[technician_key]` (Many-to-One, Single Filter)
- `FactScheduleAssignments[date_key]` $\to$ `DimDate[date_key]` (Many-to-One, Single Filter)
- `FactDisruptions[disruption_type_key]` $\to$ `DimDisruptionType[disruption_type_key]` (Many-to-One, Single Filter)
- `FactDisruptions[date_key]` $\to$ `DimDate[date_key]` (Many-to-One, Single Filter)
- `FactPartsDelays[part_key]` $\to$ `DimPart[part_key]` (Many-to-One, Single Filter)
- `FactTechnicianActivity[technician_key]` $\to$ `DimTechnician[technician_key]` (Many-to-One, Single Filter)
- `FactCustomerCommitments[workshop_key]` $\to$ `DimWorkshop[workshop_key]` (Many-to-One, Single Filter)

---

## 3. Four Core Power BI Report Pages

### Page 1: Workshop Performance
- **Executive KPI Cards**: Total Active Jobs, Total Jobs Completed, Average Job Duration, On-Time Completion Rate (%), Customer Promise Adherence (%), Overall Bay Utilisation (%), Technician Utilisation (%).
- **Visuals**:
  - *Bay Occupancy by Hour*: 100% stacked bar chart showing occupied vs idle hours across all 5 bays.
  - *Revenue & Job Volume by Job Type*: Clustered column chart tracking service volume and INR billing.
  - *Customer SLA Adherence Gauge*: Visual threshold target at 95% on-time delivery.
- **Slicers**: Date range, Workshop location, Job priority, Service category.

### Page 2: Disruption Intelligence
- **Operational Health Cards**: Total Disruptions Logged, Average Recovery Execution Time (seconds), Customer Commitments at Risk, Parts Delay Impact (minutes), Unplanned Technician Absences.
- **Visuals**:
  - *Disruptions by Category*: Donut chart (Supply Chain vs Human Resource vs Customer No-Show vs Demand Surge).
  - *Resolution Velocity Scatter Plot*: Delay magnitude (minutes) vs AI Recovery Execution Time (seconds).
  - *Chronological Event Ripple Matrix*: Tree map showing root cause disruptions and downstream delayed vehicles.

### Page 3: AI Optimisation Performance (Key Differentiator)
- **Engine Metrics**: Total Solver Runs, Optimal vs Feasible Solution Rate (%), Average Schedule Stability Score (out of 100), Schedule Churn Score, Avoided Customer Penalties (INR).
- **Comparative Analysis**:
  - *Standard Recovery vs Stability-Aware Recovery*: Side-by-side grouped bar chart comparing:
    - Technician reassignment count
    - Bay relocation count
    - Net customer delay minutes
    - Shop-floor disruption churn
  - *Solver Execution Duration*: Distribution histogram of CP-SAT solve times (sub-100ms response).
  - *Predicted vs Realized Customer ETA Variance*: Scatter plot showing SLA protection accuracy.

### Page 4: Technician and Resource Productivity
- **Workforce Metrics**: Jobs Completed per Technician, Average Productive Hours, Idle Time per Shift, Specialist Jobs Ratio.
- **Visuals**:
  - *Technician Workload & Skill Level Matrix*: Heatmap showing technician proficiency level (L1–L5) vs hours scheduled.
  - *Bay Bottleneck Analysis*: Average queue waiting time per bay type (diagnostics, heavy repair, EV specialist, general).
  - *Parts Waiting Time Impact*: Horizontal bar chart highlighting blocked hours by missing SKU.

---

## 4. Eight Documented KPI Formulas (Objective D)

| # | KPI Name | Mathematical Formula | Time Window / Exclusions | Data Source |
|---|---|---|---|---|
| **1** | **Bay Utilisation** | $\frac{\sum \text{Occupied Bay Minutes}}{\sum \text{Available Bay Minutes}} \times 100$ | Working hours only (`08:30–19:30 IST`), excludes planned shop closure | `FactScheduleAssignments`, `DimBay` |
| **2** | **Technician Utilisation** | $\frac{\sum \text{Scheduled Work Minutes}}{\sum \text{Available Shift Minutes}} \times 100$ | Standard technician shift, excludes approved breaks & absence | `FactTechnicianActivity`, `DimTechnician` |
| **3** | **Schedule Churn** | $100.0 - \text{StabilityScore}$ (weighted reassignment penalty) | Measured across consecutive `ScheduleVersion` diffs | `FactOptimisationRuns` |
| **4** | **Customer Promise Adherence** | $\frac{\text{Completed On-Time}}{\text{Total Customer Commitments}} \times 100$ | Only jobs with valid committed delivery timestamp | `FactCustomerCommitments` |
| **5** | **Average Recovery Time** | $\text{Avg}(\text{ScheduleVersion.created\_at} - \text{DisruptionEvent.created\_at})$ | From event arrival to committed schedule version | `FactDisruptions` |
| **6** | **Technician Idle Time** | $\text{Shift Minutes} - \text{Active Scheduled Work Minutes}$ | Available working time not on active job, excludes lunch break | `FactTechnicianActivity` |
| **7** | **Parts Delay Impact** | $\sum \text{Delay Minutes for Jobs Blocked by Stock Shortage}$ | Jobs with `JobPart.quantity_on_hand < quantity_required` | `FactPartsDelays` |
| **8** | **Recovery Effectiveness** | $\frac{\text{Baseline Delay} - \text{Realized Delay}}{\text{Baseline Delay}} \times 100$ | Avoided delay minutes and retained stability budget | `FactOptimisationRuns`, `FactCustomerCommitments` |

---

## 5. Power BI Setup & Connection Guide

### Option 1: Direct PostgreSQL Connection
1. Open **Power BI Desktop**.
2. Click **Get Data** $\to$ **PostgreSQL database**.
3. Server: `localhost:5432`, Database: `garageos`.
4. In the Navigator dialog, expand the `analytics` schema.
5. Select all 7 fact tables and 9 dimension tables.
6. Choose **Import** or **DirectQuery**.
7. In the **Model view**, confirm the relationships match the Star Schema diagram above.
8. Import the measures from `database/analytics/dax_measures.dax`.

### Option 2: REST Data Ingestion (Zero-Postgres Local Testing)
1. In Power BI Desktop, click **Get Data** $\to$ **Blank Query**.
2. Open the **Advanced Editor**.
3. Paste the M script from `database/analytics/power_query_m.txt` for each table endpoint:
   - `http://localhost:8000/api/v1/analytics/facts/jobs`
   - `http://localhost:8000/api/v1/analytics/facts/disruptions`
   - `http://localhost:8000/api/v1/analytics/facts/optimisation-runs`
   - `http://localhost:8000/api/v1/analytics/facts/customer-commitments`
4. Click **Close & Apply**.
