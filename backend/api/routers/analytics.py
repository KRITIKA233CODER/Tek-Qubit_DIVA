"""Analytics and Power BI Data Ingestion Endpoints."""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.api.deps import get_active_workshop
from database.analytics.service import AnalyticsDataService
from database.models import Workshop
from database.session import get_db

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/kpis/summary")
def get_kpi_summary(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> dict[str, Any]:
    """Return all 8 documented operational intelligence KPIs for Power BI dashboards."""
    service = AnalyticsDataService(db, workshop)
    return service.calculate_all_kpis()


# -----------------------------------------------------------------------------
# FACT ENDPOINTS FOR POWER BI / POWER QUERY
# -----------------------------------------------------------------------------

@router.get("/facts/jobs")
def get_fact_jobs(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    """Return FactJobs records."""
    service = AnalyticsDataService(db, workshop)
    return service.get_fact_jobs()


@router.get("/facts/assignments")
def get_fact_assignments(
    version_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    """Return FactScheduleAssignments records."""
    service = AnalyticsDataService(db, workshop)
    return service.get_fact_schedule_assignments(version_id=version_id)


@router.get("/facts/disruptions")
def get_fact_disruptions(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    """Return FactDisruptions records."""
    service = AnalyticsDataService(db, workshop)
    return service.get_fact_disruptions()


@router.get("/facts/optimisation-runs")
def get_fact_optimisation_runs(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    """Return FactOptimisationRuns records."""
    service = AnalyticsDataService(db, workshop)
    return service.get_fact_optimisation_runs()


@router.get("/facts/technician-activity")
def get_fact_technician_activity(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    """Return FactTechnicianActivity records."""
    service = AnalyticsDataService(db, workshop)
    return service.get_fact_technician_activity()


@router.get("/facts/parts-delays")
def get_fact_parts_delays(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    """Return FactPartsDelays records."""
    service = AnalyticsDataService(db, workshop)
    return service.get_fact_parts_delays()


@router.get("/facts/customer-commitments")
def get_fact_customer_commitments(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    """Return FactCustomerCommitments records."""
    service = AnalyticsDataService(db, workshop)
    return service.get_fact_customer_commitments()


# -----------------------------------------------------------------------------
# DIMENSION ENDPOINTS FOR POWER BI / POWER QUERY
# -----------------------------------------------------------------------------

@router.get("/dimensions/workshop")
def get_dim_workshop(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    service = AnalyticsDataService(db, workshop)
    return service.get_dim_workshop()


@router.get("/dimensions/technicians")
def get_dim_technicians(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    service = AnalyticsDataService(db, workshop)
    return service.get_dim_technician()


@router.get("/dimensions/bays")
def get_dim_bays(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    service = AnalyticsDataService(db, workshop)
    return service.get_dim_bay()


@router.get("/dimensions/job-types")
def get_dim_job_types(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    service = AnalyticsDataService(db, workshop)
    return service.get_dim_job_type()


@router.get("/dimensions/parts")
def get_dim_parts(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    service = AnalyticsDataService(db, workshop)
    return service.get_dim_part()


@router.get("/dimensions/disruption-types")
def get_dim_disruption_types(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    service = AnalyticsDataService(db, workshop)
    return service.get_dim_disruption_type()


@router.get("/dimensions/autonomy-levels")
def get_dim_autonomy_levels(
    db: Session = Depends(get_db),
    workshop: Workshop = Depends(get_active_workshop),
) -> list[dict[str, Any]]:
    service = AnalyticsDataService(db, workshop)
    return service.get_dim_autonomy_level()


@router.get("/star-schema")
def get_star_schema_metadata() -> dict[str, Any]:
    """Return the complete star schema architectural specification and relationships."""
    return {
        "architecture": "Star Schema for Automotive Workshop Intelligence",
        "fact_tables": [
            "FactJobs",
            "FactScheduleAssignments",
            "FactDisruptions",
            "FactOptimisationRuns",
            "FactTechnicianActivity",
            "FactPartsDelays",
            "FactCustomerCommitments",
        ],
        "dimension_tables": [
            "DimDate",
            "DimTime",
            "DimWorkshop",
            "DimTechnician",
            "DimBay",
            "DimJobType",
            "DimPart",
            "DimDisruptionType",
            "DimAutonomyLevel",
        ],
        "relationships": [
            {"from": "FactJobs.job_type_key", "to": "DimJobType.job_type_key", "cardinality": "ManyToOne"},
            {"from": "FactJobs.workshop_key", "to": "DimWorkshop.workshop_key", "cardinality": "ManyToOne"},
            {"from": "FactScheduleAssignments.bay_key", "to": "DimBay.bay_key", "cardinality": "ManyToOne"},
            {"from": "FactScheduleAssignments.technician_key", "to": "DimTechnician.technician_key", "cardinality": "ManyToOne"},
            {"from": "FactScheduleAssignments.date_key", "to": "DimDate.date_key", "cardinality": "ManyToOne"},
            {"from": "FactDisruptions.disruption_type_key", "to": "DimDisruptionType.disruption_type_key", "cardinality": "ManyToOne"},
            {"from": "FactPartsDelays.part_key", "to": "DimPart.part_key", "cardinality": "ManyToOne"},
            {"from": "FactTechnicianActivity.technician_key", "to": "DimTechnician.technician_key", "cardinality": "ManyToOne"},
        ],
    }
