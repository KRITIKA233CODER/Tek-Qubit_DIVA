"""Deterministic Indian workshop baseline seed for GARAGEOS Phase 1."""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.config import get_settings, ist_dt
from database.base import deterministic_id
from database.models import (
    Assignment,
    AuditLog,
    Bay,
    Customer,
    CustomerPromise,
    DisruptionEvent,
    Job,
    JobDependency,
    JobPart,
    Part,
    ScheduleVersion,
    Technician,
    TechnicianSkill,
    Vehicle,
    Workshop,
)
from database.seed.validator import validate_schedule_version

WORKSHOP_KEY = "workshop:GARAGEOS-BLR-01"
SCHEDULE_V1_KEY = "schedule_version:GARAGEOS-BLR-01:v1"


def clear_workshop_data(db: Session) -> None:
    """Delete all persisted rows in FK-safe order for a clean deterministic reset."""
    # Clear circular pointer first
    for ws in db.scalars(select(Workshop)):
        ws.active_schedule_version_id = None
    for sv in db.scalars(select(ScheduleVersion)):
        sv.trigger_event_id = None
    db.flush()

    for model in (
        AuditLog,
        Assignment,
        DisruptionEvent,
        ScheduleVersion,
        CustomerPromise,
        JobPart,
        JobDependency,
        Job,
        Part,
        Vehicle,
        Customer,
        TechnicianSkill,
        Technician,
        Bay,
        Workshop,
    ):
        db.execute(delete(model))
    db.flush()


def seed_indian_workshop(
    db: Session,
    *,
    operational_date: date | None = None,
    action_name: str = "seed.initialized",
    actor_id: str = "seed_runner",
) -> dict[str, Any]:
    """Populate the deterministic 5-bay, 6-tech, 10-job, 8-part Indian workshop baseline."""
    settings = get_settings()
    op_date = operational_date or settings.operational_date
    tz_name = settings.timezone

    existing = db.scalar(select(Workshop).where(Workshop.code == "GARAGEOS-BLR-01"))
    if existing is not None:
        return {
            "workshop_id": existing.id,
            "active_schedule_version_id": existing.active_schedule_version_id,
            "already_seeded": True,
        }

    workshop_id = deterministic_id(WORKSHOP_KEY)
    version_1_id = deterministic_id(SCHEDULE_V1_KEY)

    workshop = Workshop(
        id=workshop_id,
        code="GARAGEOS-BLR-01",
        name="GarageOS AutoCare - Koramangala Hub",
        city="Bengaluru",
        state="Karnataka",
        timezone=tz_name,
        currency="INR",
        open_time=time(8, 30),
        close_time=time(19, 30),
        operational_date=op_date,
        active_schedule_version_id=None,
        auto_execute_low_risk=True,
        planned_state="open",
        reported_state="open",
        verified_state="verified_open",
    )
    db.add(workshop)
    db.flush()

    # 1. Five Bays
    bay_specs = [
        (
            "BAY-01",
            "Express Lube & PMS Bay 1",
            "general_service",
            ["periodic_service", "quick_inspection", "brake_service"],
        ),
        (
            "BAY-02",
            "Express Lube & PMS Bay 2",
            "general_service",
            ["periodic_service", "quick_inspection", "brake_service"],
        ),
        (
            "BAY-03",
            "Heavy Mechanical & Hydraulic Lift Bay",
            "mechanical_lift",
            ["clutch_overhaul", "suspension_repair", "engine_mechanical"],
        ),
        (
            "BAY-04",
            "EV High-Voltage & Diagnostics Bay",
            "ev_diagnostics",
            ["ev_battery_diag", "ev_thermal_service", "ecu_scan"],
        ),
        (
            "BAY-05",
            "Wheel Alignment, ADAS & AC Bay",
            "wheel_alignment",
            ["wheel_alignment", "adas_calibration", "ac_compressor_service"],
        ),
    ]
    bays: dict[str, Bay] = {}
    for code, name, bay_type, supported in bay_specs:
        bay = Bay(
            id=deterministic_id(f"bay:{code}"),
            workshop_id=workshop_id,
            code=code,
            name=name,
            bay_type=bay_type,
            supported_job_types=supported,
            capacity=1,
            is_active=True,
            planned_state="available",
            reported_state="idle",
            verified_state="verified_ready",
        )
        bays[code] = bay
        db.add(bay)

    # 2. Six Technicians + Skill Matrix (including 2 specialist skill categories)
    tech_specs = [
        ("TECH-01", "Rajesh Nair", "+91-98450-11001", time(8, 30), time(17, 30), Decimal("450.00")),
        ("TECH-02", "Suresh Gowda", "+91-98450-11002", time(8, 30), time(17, 30), Decimal("520.00")),
        ("TECH-03", "Vikram Sharma", "+91-98450-11003", time(9, 0), time(18, 0), Decimal("680.00")),
        ("TECH-04", "Priya Menon", "+91-98450-11004", time(9, 30), time(18, 30), Decimal("720.00")),
        ("TECH-05", "Amit Verma", "+91-98450-11005", time(8, 30), time(17, 30), Decimal("420.00")),
        ("TECH-06", "Karthik Reddy", "+91-98450-11006", time(10, 0), time(19, 0), Decimal("580.00")),
    ]
    techs: dict[str, Technician] = {}
    for emp_code, full_name, phone, s_start, s_end, rate in tech_specs:
        tech = Technician(
            id=deterministic_id(f"tech:{emp_code}"),
            workshop_id=workshop_id,
            employee_code=emp_code,
            full_name=full_name,
            phone=phone,
            shift_start=s_start,
            shift_end=s_end,
            hourly_rate_inr=rate,
            is_active=True,
            planned_state="on_shift",
            reported_state="present",
            verified_state="verified_on_floor",
        )
        techs[emp_code] = tech
        db.add(tech)

    skill_specs = [
        # TECH-01
        ("TECH-01", "general_service", "General Periodic Maintenance", "core", 5),
        ("TECH-01", "brake_suspension", "Brakes & Suspension Systems", "core", 4),
        # TECH-02
        ("TECH-02", "engine_mechanical", "Engine & Drivetrain Overhaul", "core", 5),
        ("TECH-02", "brake_suspension", "Brakes & Suspension Systems", "core", 4),
        # TECH-03 (Specialist 1: ev_hv_diagnostics)
        ("TECH-03", "ev_hv_diagnostics", "EV High-Voltage & Thermal Diagnostics", "specialist", 5),
        ("TECH-03", "general_service", "General Periodic Maintenance", "core", 3),
        # TECH-04 (Specialist 2: adas_ecu_calibration)
        ("TECH-04", "adas_ecu_calibration", "ADAS Radar/Camera & ECU Calibration", "specialist", 5),
        ("TECH-04", "wheel_alignment_ac", "Wheel Alignment & HVAC Systems", "core", 4),
        # TECH-05
        ("TECH-05", "general_service", "General Periodic Maintenance", "core", 4),
        ("TECH-05", "wheel_alignment_ac", "Wheel Alignment & HVAC Systems", "core", 3),
        # TECH-06 (Backup specialist for both specialist categories + mechanical)
        ("TECH-06", "ev_hv_diagnostics", "EV High-Voltage & Thermal Diagnostics", "specialist", 4),
        ("TECH-06", "adas_ecu_calibration", "ADAS Radar/Camera & ECU Calibration", "specialist", 3),
        ("TECH-06", "engine_mechanical", "Engine & Drivetrain Overhaul", "core", 4),
    ]
    for emp_code, s_code, s_name, s_cat, lvl in skill_specs:
        db.add(
            TechnicianSkill(
                id=deterministic_id(f"skill:{emp_code}:{s_code}"),
                technician_id=techs[emp_code].id,
                skill_code=s_code,
                skill_name=s_name,
                skill_category=s_cat,
                proficiency_level=lvl,
                is_certified=True,
            )
        )

    # 3. Eight Spare Parts (INR pricing)
    part_specs = [
        ("PRT-OIL-5W30", "Synthetic Engine Oil 5W-30 (4L)", "lubricants", Decimal("2450.00"), 12, 2, 3),
        ("PRT-FLT-OIL", "OEM Spin-On Oil Filter", "filters", Decimal("480.00"), 15, 2, 4),
        ("PRT-BRK-PAD", "Ceramic Front Brake Pad Set", "brakes", Decimal("3200.00"), 6, 2, 2),
        ("PRT-CLU-KIT", "Dual-Mass Clutch & Release Kit", "drivetrain", Decimal("11500.00"), 3, 1, 1),
        ("PRT-EV-COOL", "EV Battery Thermal Coolant (2L)", "ev_thermal", Decimal("1850.00"), 5, 2, 2),
        ("PRT-AC-COMP", "Inverter AC Compressor Assembly", "hvac", Decimal("14800.00"), 2, 1, 1),
        ("PRT-CAM-SENS", "ADAS Calibration Shim & Bracket Kit", "adas", Decimal("2100.00"), 4, 1, 1),
        ("PRT-SUS-ARM", "Lower Control Arm Bushing Pair", "suspension", Decimal("2950.00"), 4, 1, 1),
    ]
    parts: dict[str, Part] = {}
    for sku, name, cat, price, on_hand, reserved, reorder in part_specs:
        part = Part(
            id=deterministic_id(f"part:{sku}"),
            workshop_id=workshop_id,
            sku=sku,
            name=name,
            category=cat,
            unit_price_inr=price,
            quantity_on_hand=on_hand,
            reserved_quantity=reserved,
            reorder_level=reorder,
            supplier_lead_time_hours=4,
            expected_arrival_at=None,
            planned_state="in_stock",
            reported_state="in_stock",
            verified_state="verified_in_stock",
        )
        parts[sku] = part
        db.add(part)

    # 4. Customers and Indian Vehicles
    customer_vehicle_specs = [
        ("CUST-01", "Ananya Deshmukh", "+91-98801-22001", "en", "priority", "KA-01-MJ-4821", "Maruti Suzuki", "Baleno Alpha", "petrol", 2023, 21400),
        ("CUST-02", "Rohan Kulkarni", "+91-98801-22002", "en", "standard", "KA-05-NB-1192", "Hyundai", "Creta SX", "diesel", 2022, 34800),
        ("CUST-03", "Deepika Rao", "+91-98801-22003", "en", "fleet", "KA-03-HT-7740", "Mahindra", "XUV700 AX7", "diesel", 2023, 48200),
        ("CUST-04", "Siddharth Iyer", "+91-98801-22004", "en", "priority", "KA-01-EV-2026", "Tata", "Nexon EV Max", "ev", 2024, 18500),
        ("CUST-05", "Meenakshi Sundaram", "+91-98801-22005", "hi", "priority", "KA-02-MC-8834", "Toyota", "Innova Hycross", "hybrid", 2024, 29100),
        ("CUST-06", "Arjun Kapoor", "+91-98801-22006", "hi", "standard", "KA-04-ZK-3319", "Kia", "Seltos GTX", "petrol", 2021, 52300),
        ("CUST-07", "Kavita Sharma", "+91-98801-22007", "hi", "standard", "KA-51-AB-6104", "Honda", "City e:HEV", "hybrid", 2023, 39600),
    ]
    customers: dict[str, Customer] = {}
    vehicles: dict[str, Vehicle] = {}
    for c_code, c_name, phone, lang, tier, reg, make, model, fuel, year, odo in customer_vehicle_specs:
        cust = Customer(
            id=deterministic_id(f"customer:{c_code}"),
            workshop_id=workshop_id,
            customer_code=c_code,
            full_name=c_name,
            phone=phone,
            preferred_language=lang,
            whatsapp_opt_in=True,
            tier=tier,
        )
        customers[c_code] = cust
        db.add(cust)

        veh = Vehicle(
            id=deterministic_id(f"vehicle:{reg}"),
            workshop_id=workshop_id,
            customer_id=cust.id,
            registration_number=reg,
            make=make,
            model=model,
            fuel_type=fuel,
            year=year,
            odometer_km=odo,
        )
        vehicles[reg] = veh
        db.add(veh)

    # 5. Ten Vehicle Jobs + Job Parts + Customer Promises
    job_specs = [
        # (job_code, reg, cust_code, title, job_type, skill, min_lvl, bay_type, dur, prio, weight, cost, promise_hhmm, penalty, [(sku, qty)], bay_code, tech_code, start_hhmm, end_hhmm)
        (
            "JOB-001", "KA-01-MJ-4821", "CUST-01",
            "20k km Periodic Service & Synthetic Oil Change",
            "periodic_service", "general_service", 3, "general_service", 60,
            "normal", 10, Decimal("4200.00"), "10:30", Decimal("800.00"),
            [("PRT-OIL-5W30", 1), ("PRT-FLT-OIL", 1)],
            "BAY-01", "TECH-05", "08:30", "09:30",
        ),
        (
            "JOB-002", "KA-05-NB-1192", "CUST-02",
            "Front Ceramic Brake Pad Replacement & Rotor Skim",
            "brake_service", "brake_suspension", 3, "general_service", 90,
            "high", 25, Decimal("5400.00"), "11:00", Decimal("1000.00"),
            [("PRT-BRK-PAD", 1)],
            "BAY-02", "TECH-01", "08:30", "10:00",
        ),
        (
            "JOB-003", "KA-03-HT-7740", "CUST-03",
            "Clutch Slip & Flywheel Mechanical Inspection",
            "engine_mechanical", "engine_mechanical", 3, "mechanical_lift", 60,
            "high", 30, Decimal("1800.00"), "10:30", Decimal("1000.00"),
            [],
            "BAY-03", "TECH-02", "08:30", "09:30",
        ),
        (
            "JOB-004", "KA-03-HT-7740", "CUST-03",
            "Dual-Mass Clutch & Release Kit Overhaul",
            "clutch_overhaul", "engine_mechanical", 4, "mechanical_lift", 150,
            "high", 35, Decimal("16500.00"), "13:45", Decimal("2500.00"),
            [("PRT-CLU-KIT", 1)],
            "BAY-03", "TECH-06", "10:00", "12:30",
        ),
        (
            "JOB-005", "KA-01-EV-2026", "CUST-04",
            "EV High-Voltage Battery Health & BMS Diagnostic",
            "ev_battery_diag", "ev_hv_diagnostics", 4, "ev_diagnostics", 60,
            "critical", 50, Decimal("3500.00"), "11:00", Decimal("2000.00"),
            [],
            "BAY-04", "TECH-03", "09:00", "10:00",
        ),
        (
            "JOB-006", "KA-01-EV-2026", "CUST-04",
            "EV Battery Thermal Coolant Flush & Valve Service",
            "ev_thermal_service", "ev_hv_diagnostics", 4, "ev_diagnostics", 90,
            "critical", 45, Decimal("5200.00"), "13:00", Decimal("2500.00"),
            [("PRT-EV-COOL", 2)],
            "BAY-04", "TECH-03", "10:15", "11:45",
        ),
        (
            "JOB-007", "KA-02-MC-8834", "CUST-05",
            "Lower Control Arm Bushing & Suspension Repair",
            "suspension_repair", "brake_suspension", 3, "mechanical_lift", 90,
            "high", 30, Decimal("6800.00"), "15:15", Decimal("1500.00"),
            [("PRT-SUS-ARM", 1)],
            "BAY-03", "TECH-01", "12:45", "14:15",
        ),
        (
            "JOB-008", "KA-02-MC-8834", "CUST-05",
            "Wheel Alignment & ADAS Front Camera Calibration",
            "adas_calibration", "adas_ecu_calibration", 4, "wheel_alignment", 75,
            "high", 30, Decimal("4900.00"), "17:00", Decimal("2000.00"),
            [("PRT-CAM-SENS", 1)],
            "BAY-05", "TECH-04", "14:30", "15:45",
        ),
        (
            "JOB-009", "KA-04-ZK-3319", "CUST-06",
            "Inverter AC Compressor Replacement & Recharge",
            "ac_compressor_service", "wheel_alignment_ac", 3, "wheel_alignment", 120,
            "normal", 15, Decimal("18200.00"), "13:00", Decimal("1200.00"),
            [("PRT-AC-COMP", 1)],
            "BAY-05", "TECH-04", "09:30", "11:30",
        ),
        (
            "JOB-010", "KA-51-AB-6104", "CUST-07",
            "40k km Express Periodic Service & Brake Pad Service",
            "periodic_service", "general_service", 3, "general_service", 75,
            "normal", 15, Decimal("5900.00"), "12:30", Decimal("900.00"),
            [("PRT-OIL-5W30", 1), ("PRT-FLT-OIL", 1), ("PRT-BRK-PAD", 1)],
            "BAY-01", "TECH-05", "10:00", "11:15",
        ),
    ]

    # Create Schedule Version 1 first so all assignments belong to it
    schedule_v1 = ScheduleVersion(
        id=version_1_id,
        workshop_id=workshop_id,
        version_number=1,
        parent_version_id=None,
        trigger_event_id=None,
        label="Initial Daily Baseline Schedule",
        status="active",
        is_active=True,
        solver_status="baseline",
        stability_score=100.0,
        total_delay_min=0,
        created_by="seed_runner",
    )
    db.add(schedule_v1)
    db.flush()

    workshop.active_schedule_version_id = version_1_id

    jobs: dict[str, Job] = {}
    for (
        j_code, reg, cust_code, title, j_type, req_skill, min_lvl, req_bay_type,
        dur, prio, weight, cost_inr, promise_hhmm, penalty_inr, req_parts,
        bay_code, tech_code, start_hhmm, end_hhmm
    ) in job_specs:
        job_id = deterministic_id(f"job:{j_code}")
        job = Job(
            id=job_id,
            workshop_id=workshop_id,
            vehicle_id=vehicles[reg].id,
            job_code=j_code,
            title=title,
            description=f"{title} for {vehicles[reg].make} {vehicles[reg].model} ({reg}).",
            job_type=j_type,
            required_skill_code=req_skill,
            min_skill_level=min_lvl,
            required_bay_type=req_bay_type,
            estimated_duration_min=dur,
            priority=prio,
            priority_weight=weight,
            estimated_cost_inr=cost_inr,
            is_walk_in=False,
            earliest_start_at=ist_dt(op_date, "08:30", tz_name),
            planned_state="scheduled",
            reported_state="not_started",
            verified_state="unverified",
        )
        jobs[j_code] = job
        db.add(job)

        for sku, qty in req_parts:
            db.add(
                JobPart(
                    id=deterministic_id(f"job_part:{j_code}:{sku}"),
                    job_id=job_id,
                    part_id=parts[sku].id,
                    quantity_required=qty,
                    planned_state="allocated",
                    reported_state="allocated",
                    verified_state="verified_available",
                )
            )

        db.add(
            CustomerPromise(
                id=deterministic_id(f"promise:{j_code}"),
                workshop_id=workshop_id,
                job_id=job_id,
                customer_id=customers[cust_code].id,
                promised_at=ist_dt(op_date, promise_hhmm, tz_name),
                grace_window_min=15,
                sla_penalty_inr=penalty_inr,
                last_notified_at=ist_dt(op_date, "08:00", tz_name),
                planned_state="on_track",
                reported_state="communicated",
                verified_state="pending",
            )
        )

        db.add(
            Assignment(
                id=deterministic_id(f"assignment:v1:{j_code}"),
                workshop_id=workshop_id,
                schedule_version_id=version_1_id,
                job_id=job_id,
                bay_id=bays[bay_code].id,
                technician_id=techs[tech_code].id,
                planned_start_at=ist_dt(op_date, start_hhmm, tz_name),
                planned_end_at=ist_dt(op_date, end_hhmm, tz_name),
                actual_start_at=None,
                actual_end_at=None,
                is_locked=False,
                planned_state="scheduled",
                reported_state="pending",
                verified_state="unverified",
            )
        )

    # 6. Job Dependencies (DAG)
    dep_specs = [
        ("JOB-003", "JOB-004", "inspection_before_repair", 15, True),
        ("JOB-005", "JOB-006", "inspection_before_repair", 15, True),
        ("JOB-007", "JOB-008", "finish_to_start", 15, True),
    ]
    for pred_code, succ_code, dep_type, gap, is_hard in dep_specs:
        db.add(
            JobDependency(
                id=deterministic_id(f"dep:{pred_code}:{succ_code}"),
                workshop_id=workshop_id,
                predecessor_job_id=jobs[pred_code].id,
                successor_job_id=jobs[succ_code].id,
                dependency_type=dep_type,
                min_gap_min=gap,
                is_hard=is_hard,
            )
        )

    # 7. Audit Log baseline entry
    db.add(
        AuditLog(
            id=deterministic_id(f"audit:{action_name}:{op_date.isoformat()}"),
            workshop_id=workshop_id,
            actor_type="system",
            actor_id=actor_id,
            action=action_name,
            entity_type="schedule_version",
            entity_id=version_1_id,
            schedule_version_id=version_1_id,
            before_state=None,
            after_state={
                "version_number": 1,
                "bays": 5,
                "technicians": 6,
                "jobs": 10,
                "parts": 8,
                "dependencies": 3,
            },
            metadata_json={"timezone": tz_name, "currency": "INR"},
        )
    )
    db.flush()

    validation = validate_schedule_version(db, version_1_id)
    if not validation.is_valid:
        raise ValueError(f"Seeded baseline schedule failed hard-constraint validation: {validation.violations}")

    db.commit()
    return {
        "workshop_id": workshop_id,
        "active_schedule_version_id": version_1_id,
        "already_seeded": False,
        "counts": {
            "bays": len(bay_specs),
            "technicians": len(tech_specs),
            "technician_skills": len(skill_specs),
            "customers": len(customers),
            "vehicles": len(vehicles),
            "jobs": len(job_specs),
            "job_dependencies": len(dep_specs),
            "parts": len(part_specs),
            "assignments": len(job_specs),
        },
    }


def reset_demo_database(
    db: Session,
    *,
    operational_date: date | None = None,
    actor_id: str = "admin",
) -> dict[str, Any]:
    """Wipe and deterministically re-seed the demo workshop baseline."""
    clear_workshop_data(db)
    return seed_indian_workshop(
        db,
        operational_date=operational_date,
        action_name="demo.reset",
        actor_id=actor_id,
    )
