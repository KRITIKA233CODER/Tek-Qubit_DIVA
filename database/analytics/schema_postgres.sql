-- ============================================================================
-- GARAGEOS Star Schema & Analytical Views for Power BI Reporting
-- Target: PostgreSQL / Analytical Mart
-- Compatibility: Connectable via DirectQuery, Import Mode, or Power Query
-- ============================================================================

-- Create dedicated analytics reporting schema
CREATE SCHEMA IF NOT EXISTS analytics;

-- ----------------------------------------------------------------------------
-- 1. DIMENSION VIEWS
-- ----------------------------------------------------------------------------

-- DimDate: Generates workshop operational calendar dates
CREATE OR REPLACE VIEW analytics.dim_date AS
SELECT
    TO_CHAR(d::date, 'YYYYMMDD')::integer AS date_key,
    d::date AS full_date,
    EXTRACT(ISODOW FROM d)::integer AS day_of_week,
    TO_CHAR(d, 'Day') AS day_name,
    EXTRACT(DAY FROM d)::integer AS day_of_month,
    EXTRACT(MONTH FROM d)::integer AS month,
    TO_CHAR(d, 'Month') AS month_name,
    EXTRACT(QUARTER FROM d)::integer AS quarter,
    EXTRACT(YEAR FROM d)::integer AS year,
    CASE WHEN EXTRACT(ISODOW FROM d) IN (6, 7) THEN true ELSE false END AS is_weekend,
    CASE WHEN EXTRACT(ISODOW FROM d) != 7 THEN true ELSE false END AS is_operating_day
FROM generate_series('2026-01-01'::date, '2026-12-31'::date, '1 day'::interval) d;

-- DimTime: 1-minute resolution operational time grid (08:30 to 19:30 IST focus)
CREATE OR REPLACE VIEW analytics.dim_time AS
SELECT
    (EXTRACT(HOUR FROM t) * 100 + EXTRACT(MINUTE FROM t))::integer AS time_key,
    TO_CHAR(t, 'HH24:MI') AS time_str,
    EXTRACT(HOUR FROM t)::integer AS hour,
    EXTRACT(MINUTE FROM t)::integer AS minute,
    CASE 
        WHEN EXTRACT(HOUR FROM t) < 12 THEN 'Morning'
        WHEN EXTRACT(HOUR FROM t) < 16 THEN 'Afternoon'
        ELSE 'Evening'
    END AS period,
    CASE 
        WHEN t >= '08:30:00'::time AND t <= '19:30:00'::time THEN true
        ELSE false
    END AS is_operational_hour
FROM generate_series('2026-01-01 00:00:00'::timestamp, '2026-01-01 23:59:00'::timestamp, '1 minute'::interval) t;

-- DimWorkshop: Workshop facility attributes
CREATE OR REPLACE VIEW analytics.dim_workshop AS
SELECT
    w.id AS workshop_key,
    w.id AS workshop_id,
    w.name AS workshop_name,
    w.code AS workshop_code,
    w.city,
    w.timezone,
    w.currency,
    w.operating_start_time::text AS open_time,
    w.operating_end_time::text AS close_time,
    w.created_at
FROM workshops w;

-- DimTechnician: Technician workforce attributes and skill summaries
CREATE OR REPLACE VIEW analytics.dim_technician AS
SELECT
    t.id AS technician_key,
    t.id AS technician_id,
    t.workshop_id,
    t.employee_code,
    t.full_name,
    t.phone,
    t.is_active,
    t.shift_start::text AS shift_start,
    t.shift_end::text AS shift_end,
    COUNT(ts.id)::integer AS certified_skills_count,
    COALESCE(MAX(ts.proficiency_level), 1) AS highest_proficiency_level,
    BOOL_OR(ts.skill_code = 'ev_hv_diagnostics') AS is_ev_specialist,
    BOOL_OR(ts.skill_code = 'automatic_transmission') AS is_transmission_specialist
FROM technicians t
LEFT JOIN technician_skills ts ON t.id = ts.technician_id
GROUP BY t.id, t.workshop_id, t.employee_code, t.full_name, t.phone, t.is_active, t.shift_start, t.shift_end;

-- DimBay: Bay infrastructure and capability attributes
CREATE OR REPLACE VIEW analytics.dim_bay AS
SELECT
    b.id AS bay_key,
    b.id AS bay_id,
    b.workshop_id,
    b.bay_code,
    b.name AS bay_name,
    b.bay_type,
    b.is_active,
    CASE 
        WHEN b.bay_type = 'ev_specialist' THEN 'EV Certified Lift'
        WHEN b.bay_type = 'heavy_repair' THEN 'Heavy Two-Post Lift'
        WHEN b.bay_type = 'diagnostics' THEN 'Scantool & Scissor Lift'
        ELSE 'General Two-Post Lift'
    END AS lift_equipment_type
FROM bays b;

-- DimJobType: Classification of vehicle service work
CREATE OR REPLACE VIEW analytics.dim_job_type AS
SELECT DISTINCT
    j.job_type AS job_type_key,
    j.job_type AS job_type_code,
    INITCAP(REPLACE(j.job_type, '_', ' ')) AS job_type_name,
    j.required_bay_type,
    j.required_skill_code
FROM jobs j;

-- DimPart: Spare parts catalog
CREATE OR REPLACE VIEW analytics.dim_part AS
SELECT
    p.id AS part_key,
    p.id AS part_id,
    p.workshop_id,
    p.sku,
    p.name AS part_name,
    p.category,
    p.unit_price_inr,
    p.reorder_level,
    p.supplier_lead_time_hours
FROM parts p;

-- DimDisruptionType: Taxonomy of workshop disruptions
CREATE OR REPLACE VIEW analytics.dim_disruption_type AS
SELECT * FROM (
    VALUES 
        ('PART_DELAY', 'Spare Part Delayed', 'Supply Chain', 'Medium', 'Search substitute vendor or re-sequence jobs'),
        ('TECHNICIAN_ABSENCE', 'Technician Unplanned Absence', 'Human Resource', 'High', 'Reassign to cross-skilled backup technician'),
        ('CUSTOMER_NO_SHOW', 'Customer Booking No-Show', 'Customer Behaviour', 'Low', 'Release bay slot and advance queued jobs'),
        ('URGENT_WALK_IN', 'Urgent EV / VIP Walk-in', 'Demand Surge', 'High', 'Schedule into priority buffer slot with minimal churn'),
        ('JOB_OVERRUN', 'Service Job Duration Overrun', 'Technical Complication', 'Medium', 'Extend current bay window or relocate successor job')
) AS t(disruption_type_key, disruption_name, disruption_category, severity_tier, standard_resolution_protocol);

-- DimAutonomyLevel: Controlled execution governance levels
CREATE OR REPLACE VIEW analytics.dim_autonomy_level AS
SELECT * FROM (
    VALUES
        ('LEVEL_1_ASSIST', 'Level 1: Assist Mode', 'AI Co-pilot: Every schedule repair requires human manager approval', true),
        ('LEVEL_2_CONDITIONAL', 'Level 2: Conditional Autonomy', 'Autonomous commit for low-risk repairs (churn <= 2, delay <= 30m, 0 SLA breach)', false),
        ('LEVEL_3_POLICY', 'Level 3: Policy-Based Autonomy', 'Autonomous commit within strict SLA envelopes; manager escalation on breach', false)
) AS t(autonomy_level_key, level_name, description, requires_manager_approval);


-- ----------------------------------------------------------------------------
-- 2. FACT VIEWS
-- ----------------------------------------------------------------------------

-- FactJobs: Granular job lifecycle and SLA fulfillment
CREATE OR REPLACE VIEW analytics.fact_jobs AS
SELECT
    j.id AS job_key,
    j.id AS job_id,
    j.workshop_id AS workshop_key,
    j.vehicle_id,
    j.job_type AS job_type_key,
    j.job_code,
    j.title,
    j.priority,
    j.estimated_duration_min AS planned_duration_min,
    j.estimated_cost_inr AS cost_inr,
    j.is_walk_in,
    j.planned_state,
    j.reported_state,
    j.verified_state,
    cp.promised_at AS customer_promised_at,
    cp.estimated_delivery_at AS predicted_delivery_at,
    cp.delay_minutes AS sla_delay_minutes,
    COALESCE(cp.is_breached, false) AS is_sla_breached,
    COALESCE(cp.sla_penalty_inr, 0.0) AS sla_penalty_inr,
    CASE 
        WHEN j.reported_state = 'completed' AND COALESCE(cp.delay_minutes, 0) <= 0 THEN true
        WHEN j.reported_state = 'completed' AND COALESCE(cp.delay_minutes, 0) > 0 THEN false
        ELSE NULL
    END AS is_completed_on_time,
    j.created_at
FROM jobs j
LEFT JOIN customer_promises cp ON j.id = cp.job_id;

-- FactScheduleAssignments: Time-windowed allocations per schedule version
CREATE OR REPLACE VIEW analytics.fact_schedule_assignments AS
SELECT
    a.id AS assignment_key,
    a.id AS assignment_id,
    a.workshop_id AS workshop_key,
    a.schedule_version_id,
    sv.version_number,
    sv.is_active AS is_version_active,
    a.job_id,
    a.bay_id AS bay_key,
    a.technician_id AS technician_key,
    TO_CHAR(a.planned_start_at::date, 'YYYYMMDD')::integer AS date_key,
    (EXTRACT(HOUR FROM a.planned_start_at) * 100 + EXTRACT(MINUTE FROM a.planned_start_at))::integer AS start_time_key,
    a.planned_start_at,
    a.planned_end_at,
    a.actual_start_at,
    a.actual_end_at,
    ROUND(EXTRACT(EPOCH FROM (a.planned_end_at - a.planned_start_at)) / 60)::integer AS planned_duration_min,
    CASE 
        WHEN a.actual_end_at IS NOT NULL AND a.actual_start_at IS NOT NULL 
        THEN ROUND(EXTRACT(EPOCH FROM (a.actual_end_at - a.actual_start_at)) / 60)::integer
        ELSE NULL
    END AS actual_duration_min,
    a.planned_state,
    a.reported_state,
    a.verified_state,
    a.is_locked
FROM assignments a
JOIN schedule_versions sv ON a.schedule_version_id = sv.id;

-- FactDisruptions: Recorded operational events and resolution performance
CREATE OR REPLACE VIEW analytics.fact_disruptions AS
SELECT
    de.id AS disruption_key,
    de.id AS event_id,
    de.workshop_id AS workshop_key,
    de.event_type AS disruption_type_key,
    TO_CHAR(de.created_at::date, 'YYYYMMDD')::integer AS date_key,
    de.source_channel,
    de.raw_text,
    de.validation_status,
    de.status AS disruption_lifecycle_status,
    de.extraction_confidence,
    de.base_schedule_version_id,
    de.resulting_schedule_version_id,
    sv_res.version_number AS resulting_version_number,
    CASE 
        WHEN de.resulting_schedule_version_id IS NOT NULL 
        THEN ROUND(EXTRACT(EPOCH FROM (sv_res.created_at - de.created_at)))::integer
        ELSE NULL
    END AS recovery_execution_time_seconds,
    de.created_at
FROM disruption_events de
LEFT JOIN schedule_versions sv_res ON de.resulting_schedule_version_id = sv_res.id;

-- FactOptimisationRuns: Solver run logs, objective breakdowns, and churn metrics
CREATE OR REPLACE VIEW analytics.fact_optimisation_runs AS
SELECT
    sv.id AS run_key,
    sv.id AS schedule_version_id,
    sv.workshop_id AS workshop_key,
    sv.version_number,
    sv.parent_version_id,
    sv.trigger_event_id,
    de.event_type AS trigger_event_type,
    sv.label,
    sv.status AS version_status,
    sv.is_active,
    sv.solver_status,
    sv.stability_score,
    sv.total_delay_min,
    sv.created_by,
    sv.created_at
FROM schedule_versions sv
LEFT JOIN disruption_events de ON sv.trigger_event_id = de.id;

-- FactTechnicianActivity: Productive vs Idle time aggregations per shift
CREATE OR REPLACE VIEW analytics.fact_technician_activity AS
SELECT
    t.id || '_' || TO_CHAR(a.planned_start_at::date, 'YYYYMMDD') AS activity_key,
    t.id AS technician_key,
    a.workshop_id AS workshop_key,
    TO_CHAR(a.planned_start_at::date, 'YYYYMMDD')::integer AS date_key,
    ROUND(EXTRACT(EPOCH FROM (t.shift_end - t.shift_start)) / 60)::integer AS available_shift_minutes,
    SUM(ROUND(EXTRACT(EPOCH FROM (a.planned_end_at - a.planned_start_at)) / 60))::integer AS scheduled_minutes,
    COUNT(a.id)::integer AS assigned_jobs_count,
    COUNT(CASE WHEN j.reported_state = 'completed' THEN 1 END)::integer AS completed_jobs_count,
    ROUND(
        (SUM(ROUND(EXTRACT(EPOCH FROM (a.planned_end_at - a.planned_start_at)) / 60))::numeric / 
         NULLIF(EXTRACT(EPOCH FROM (t.shift_end - t.shift_start)) / 60, 0)) * 100, 
        1
    ) AS planned_technician_utilisation_pct
FROM technicians t
JOIN assignments a ON t.id = a.technician_id
JOIN schedule_versions sv ON a.schedule_version_id = sv.id AND sv.is_active = true
JOIN jobs j ON a.job_id = j.id
GROUP BY t.id, a.workshop_id, TO_CHAR(a.planned_start_at::date, 'YYYYMMDD'), t.shift_start, t.shift_end;

-- FactPartsDelays: Component shortages and inventory blockage metrics
CREATE OR REPLACE VIEW analytics.fact_parts_delays AS
SELECT
    jp.job_id || '_' || jp.part_id AS delay_key,
    jp.part_id AS part_key,
    j.workshop_id AS workshop_key,
    jp.job_id,
    jp.quantity_required,
    p.quantity_on_hand,
    p.reserved_quantity,
    CASE 
        WHEN p.quantity_on_hand < jp.quantity_required THEN true 
        ELSE false 
    END AS is_part_shortage,
    GREATEST(0, jp.quantity_required - p.quantity_on_hand) AS shortage_quantity,
    p.supplier_lead_time_hours * 60 AS estimated_supplier_delay_min
FROM job_parts jp
JOIN parts p ON jp.part_id = p.id
JOIN jobs j ON jp.job_id = j.id;

-- FactCustomerCommitments: Promised vs realized customer ETA tracking
CREATE OR REPLACE VIEW analytics.fact_customer_commitments AS
SELECT
    cp.id AS commitment_key,
    cp.customer_id,
    cp.job_id,
    j.workshop_id AS workshop_key,
    cp.promised_at,
    cp.estimated_delivery_at,
    cp.delay_minutes,
    cp.is_breached,
    cp.sla_penalty_inr,
    cp.notification_status,
    cp.last_notified_at,
    j.reported_state AS job_reported_state,
    CASE 
        WHEN j.reported_state = 'completed' AND cp.delay_minutes <= 0 THEN 'Met SLA'
        WHEN j.reported_state = 'completed' AND cp.delay_minutes > 0 THEN 'Breached SLA'
        WHEN cp.is_breached = true THEN 'At Risk / Breached'
        ELSE 'On Track'
    END AS commitment_status
FROM customer_promises cp
JOIN jobs j ON cp.job_id = j.id;
