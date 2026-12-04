# GARAGEOS — Deterministic Indian Workshop Seed Scenario (Phase 1)

This document details the deterministic baseline scenario seeded by `database/seed/indian_workshop.py` and restored by `POST /api/v1/admin/reset-demo`.

- **Operational Date**: `2026-11-28` (`Asia/Kolkata`, UTC+05:30)
- **Workshop**: `GARAGEOS-BLR-01` — *GarageOS AutoCare - Koramangala Hub*, Bengaluru, Karnataka
- **Operating Hours**: `08:30 – 19:30 IST`
- **Currency**: `INR` (`₹`)
- **Schedule Version**: `v1` (*Initial Daily Baseline Schedule*, `is_active = true`, `solver_status = "baseline"`)

---

## 1. Five Bays

| Code | Name | Bay Type | Supported Job Types |
|---|---|---|---|
| `BAY-01` | Express Lube & PMS Bay 1 | `general_service` | `periodic_service`, `quick_inspection`, `brake_service` |
| `BAY-02` | Express Lube & PMS Bay 2 | `general_service` | `periodic_service`, `quick_inspection`, `brake_service` |
| `BAY-03` | Heavy Mechanical & Hydraulic Lift Bay | `mechanical_lift` | `clutch_overhaul`, `suspension_repair`, `engine_mechanical` |
| `BAY-04` | EV High-Voltage & Diagnostics Bay | `ev_diagnostics` | `ev_battery_diag`, `ev_thermal_service`, `ecu_scan` |
| `BAY-05` | Wheel Alignment, ADAS & AC Bay | `wheel_alignment` | `wheel_alignment`, `adas_calibration`, `ac_compressor_service` |

---

## 2. Six Technicians & Skill Matrix

Includes **2 specialist skill categories** (`ev_hv_diagnostics`, `adas_ecu_calibration`) and **4 core skill categories** (`general_service`, `brake_suspension`, `engine_mechanical`, `wheel_alignment_ac`).

| Code | Name | Shift Window (IST) | Rate (INR/hr) | Specialist Skills | Core Skills |
|---|---|---|---|---|---|
| `TECH-01` | Rajesh Nair | `08:30 – 17:30` | `₹450.00` | — | `general_service` (L5), `brake_suspension` (L4) |
| `TECH-02` | Suresh Gowda | `08:30 – 17:30` | `₹520.00` | — | `engine_mechanical` (L5), `brake_suspension` (L4) |
| `TECH-03` | Vikram Sharma | `09:00 – 18:00` | `₹680.00` | `ev_hv_diagnostics` (L5) | `general_service` (L3) |
| `TECH-04` | Priya Menon | `09:30 – 18:30` | `₹720.00` | `adas_ecu_calibration` (L5) | `wheel_alignment_ac` (L4) |
| `TECH-05` | Amit Verma | `08:30 – 17:30` | `₹420.00` | — | `general_service` (L4), `wheel_alignment_ac` (L3) |
| `TECH-06` | Karthik Reddy | `10:00 – 19:00` | `₹580.00` | `ev_hv_diagnostics` (L3), `adas_ecu_calibration` (L3) | `engine_mechanical` (L4) |

---

## 3. Eight Spare Parts

| SKU | Name | Category | Unit Price (INR) | Stock On Hand | Reserved | Reorder Level |
|---|---|---|---|---|---|---|
| `PRT-OIL-5W30` | Synthetic Engine Oil 5W-30 (4L) | `lubricants` | `₹2,450.00` | 12 | 2 | 3 |
| `PRT-FLT-OIL` | OEM Spin-On Oil Filter | `filters` | `₹480.00` | 15 | 2 | 4 |
| `PRT-BRK-PAD` | Ceramic Front Brake Pad Set | `brakes` | `₹3,200.00` | 6 | 2 | 2 |
| `PRT-CLU-KIT` | Dual-Mass Clutch & Release Kit | `drivetrain` | `₹11,500.00` | 3 | 1 | 1 |
| `PRT-EV-COOL` | EV Battery Thermal Coolant (2L) | `ev_thermal` | `₹1,850.00` | 5 | 2 | 2 |
| `PRT-AC-COMP` | Inverter AC Compressor Assembly | `hvac` | `₹14,800.00` | 2 | 1 | 1 |
| `PRT-CAM-SENS` | ADAS Calibration Shim & Bracket Kit | `adas` | `₹2,100.00` | 4 | 1 | 1 |
| `PRT-SUS-ARM` | Lower Control Arm Bushing Pair | `suspension` | `₹2,950.00` | 4 | 1 | 1 |

---

## 4. Ten Vehicle Jobs, Dependencies & Baseline Schedule (v1)

| Job | Vehicle (RTO) | Customer | Priority | Duration | Required Skill | Bay | Tech | Scheduled Window (IST) | Promised By (IST) | Est. Cost (INR) |
|---|---|---|---|---|---|---|---|---|---|---|
| `JOB-001` | `KA-01-MJ-4821` (Maruti Baleno) | Ananya Deshmukh | `normal` | 60m | `general_service` (L3) | `BAY-01` | `TECH-05` | `08:30–09:30` | `10:30` | `₹4,200.00` |
| `JOB-002` | `KA-05-NB-1192` (Hyundai Creta) | Rohan Kulkarni | `high` | 90m | `brake_suspension` (L3) | `BAY-02` | `TECH-01` | `08:30–10:00` | `11:00` | `₹5,400.00` |
| `JOB-003` | `KA-03-HT-7740` (Mahindra XUV700) | Deepika Rao | `high` | 60m | `engine_mechanical` (L3) | `BAY-03` | `TECH-02` | `08:30–09:30` | `10:30` | `₹1,800.00` |
| `JOB-004` | `KA-03-HT-7740` (Mahindra XUV700) | Deepika Rao | `high` | 150m | `engine_mechanical` (L4) | `BAY-03` | `TECH-06` | `10:00–12:30` | `13:45` | `₹16,500.00` |
| `JOB-005` | `KA-01-EV-2026` (Tata Nexon EV Max) | Siddharth Iyer | `critical` | 60m | `ev_hv_diagnostics` (L4) | `BAY-04` | `TECH-03` | `09:00–10:00` | `11:00` | `₹3,500.00` |
| `JOB-006` | `KA-01-EV-2026` (Tata Nexon EV Max) | Siddharth Iyer | `critical` | 90m | `ev_hv_diagnostics` (L4) | `BAY-04` | `TECH-03` | `10:15–11:45` | `13:00` | `₹5,200.00` |
| `JOB-007` | `KA-02-MC-8834` (Toyota Hycross) | Meenakshi Sundaram | `high` | 90m | `brake_suspension` (L3) | `BAY-03` | `TECH-01` | `12:45–14:15` | `15:15` | `₹6,800.00` |
| `JOB-008` | `KA-02-MC-8834` (Toyota Hycross) | Meenakshi Sundaram | `high` | 75m | `adas_ecu_calibration` (L4) | `BAY-05` | `TECH-04` | `14:30–15:45` | `17:00` | `₹4,900.00` |
| `JOB-009` | `KA-04-ZK-3319` (Kia Seltos GTX) | Arjun Kapoor | `normal` | 120m | `wheel_alignment_ac` (L3) | `BAY-05` | `TECH-04` | `09:30–11:30` | `13:00` | `₹18,200.00` |
| `JOB-010` | `KA-51-AB-6104` (Honda City e:HEV) | Kavita Sharma | `normal` | 75m | `general_service` (L3) | `BAY-01` | `TECH-05` | `10:00–11:15` | `12:30` | `₹5,900.00` |

### Job Dependencies (DAG)
1. `JOB-003` → `JOB-004` (`inspection_before_repair`, 15 min minimum gap, hard)
2. `JOB-005` → `JOB-006` (`inspection_before_repair`, 15 min minimum gap, hard)
3. `JOB-007` → `JOB-008` (`finish_to_start`, 15 min minimum gap, hard)
