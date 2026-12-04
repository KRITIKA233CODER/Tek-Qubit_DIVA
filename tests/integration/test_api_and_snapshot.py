"""Integration tests for FastAPI CRUD endpoints, snapshot accuracy, and reset-demo guards."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.config import get_settings


def test_health_and_workshop_endpoints(client: TestClient) -> None:
    """Health and workshop read/patch endpoints must work and audit mutations."""
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["timezone"] == "Asia/Kolkata"

    ws_resp = client.get("/api/v1/workshop")
    assert ws_resp.status_code == 200
    ws_data = ws_resp.json()
    assert ws_data["currency"] == "INR"
    assert ws_data["timezone"] == "Asia/Kolkata"

    patch_resp = client.patch(
        "/api/v1/workshop",
        json={"reported_state": "busy", "auto_execute_low_risk": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["reported_state"] == "busy"

    logs = client.get("/api/v1/audit-logs").json()
    assert any(entry["action"] == "workshop.updated" for entry in logs)


def test_normalized_snapshot_reads_live_db_counts(client: TestClient) -> None:
    """Normalized snapshot must reflect live DB state with zero hardcoded dashboard numbers."""
    snap_resp = client.get("/api/v1/workshop/snapshot")
    assert snap_resp.status_code == 200
    snap = snap_resp.json()

    assert len(snap["bays"]) == 5
    assert len(snap["technicians"]) == 6
    assert len(snap["jobs"]) == 10
    assert len(snap["parts"]) == 8
    assert len(snap["assignments"]) == 10
    assert snap["metrics"]["total_bays"] == 5
    assert snap["metrics"]["total_technicians"] == 6
    assert snap["metrics"]["specialist_skill_categories"] == 2
    assert snap["metrics"]["total_jobs"] == 10
    assert snap["metrics"]["scheduled_jobs"] == 10
    assert snap["metrics"]["in_progress_jobs"] == 0

    # Mutate a job reported_state in DB and add a 6th bay -> metrics must update dynamically
    job1_id = snap["jobs"][0]["id"]
    client.patch(f"/api/v1/jobs/{job1_id}", json={"reported_state": "in_progress"}).raise_for_status()
    client.post(
        "/api/v1/bays",
        json={
            "code": "BAY-06",
            "name": "Overflow Bay",
            "bay_type": "general_service",
            "supported_job_types": ["periodic_service"],
        },
    ).raise_for_status()

    updated_snap = client.get("/api/v1/workshop/snapshot").json()
    assert updated_snap["metrics"]["total_bays"] == 6
    assert updated_snap["metrics"]["in_progress_jobs"] == 1


def test_crud_and_schedule_version_optimistic_lock(client: TestClient) -> None:
    """Verify CRUD across parts, technicians, schedule versions, and stale version rejection."""
    # Create & update a part
    part_res = client.post(
        "/api/v1/parts",
        json={
            "sku": "PRT-WIP-01",
            "name": "Wiper Blade Pair",
            "category": "accessories",
            "unit_price_inr": "850.00",
            "quantity_on_hand": 10,
        },
    )
    assert part_res.status_code == 201
    part_id = part_res.json()["id"]
    assert client.patch(f"/api/v1/parts/{part_id}", json={"quantity_on_hand": 8}).status_code == 200
    assert client.delete(f"/api/v1/parts/{part_id}").status_code == 204

    # Create technician and upsert skill
    tech_res = client.post(
        "/api/v1/technicians",
        json={
            "employee_code": "TECH-07",
            "full_name": "Neha Kulkarni",
            "phone": "+91-98450-11007",
            "shift_start": "09:00:00",
            "shift_end": "18:00:00",
            "hourly_rate_inr": "500.00",
        },
    )
    assert tech_res.status_code == 201
    tech_id = tech_res.json()["id"]
    skills_res = client.put(
        f"/api/v1/technicians/{tech_id}/skills",
        json=[
            {
                "skill_code": "general_service",
                "skill_name": "General Periodic Maintenance",
                "skill_category": "core",
                "proficiency_level": 4,
                "is_certified": True,
            }
        ],
    )
    assert skills_res.status_code == 200
    assert len(skills_res.json()["skills"]) == 1

    # Schedule version creation & stale expected_active_version_id conflict
    v2_res = client.post(
        "/api/v1/schedule-versions",
        json={"label": "Candidate Repair v2", "created_by": "manager"},
    )
    assert v2_res.status_code == 201
    v2_id = v2_res.json()["id"]

    stale_act = client.patch(
        f"/api/v1/schedule-versions/{v2_id}",
        json={"activate": True, "expected_active_version_id": "wrong-version-id"},
    )
    assert stale_act.status_code == 409

    active_id = client.get("/api/v1/workshop").json()["active_schedule_version_id"]
    ok_act = client.patch(
        f"/api/v1/schedule-versions/{v2_id}",
        json={"activate": True, "expected_active_version_id": active_id},
    )
    assert ok_act.status_code == 200
    assert ok_act.json()["is_active"] is True


def test_reset_demo_requires_admin_token_and_demo_mode(
    client: TestClient, monkeypatch
) -> None:
    """reset-demo must enforce admin token and demo-mode guardrails."""
    # Missing token -> 401
    assert client.post("/api/v1/admin/reset-demo").status_code == 401
    # Wrong token -> 401
    assert (
        client.post(
            "/api/v1/admin/reset-demo",
            headers={"X-Admin-Token": "wrong-token"},
        ).status_code
        == 401
    )

    # Disabled in production -> 403
    monkeypatch.setenv("GARAGEOS_ENV", "production")
    monkeypatch.setenv("GARAGEOS_ALLOW_DEMO_RESET", "false")
    get_settings.cache_clear()
    assert (
        client.post(
            "/api/v1/admin/reset-demo",
            headers={"X-Admin-Token": "test-admin-secret"},
        ).status_code
        == 403
    )

    # Restore demo mode -> 200 and restores exact baseline counts
    monkeypatch.setenv("GARAGEOS_ENV", "test")
    monkeypatch.setenv("GARAGEOS_ALLOW_DEMO_RESET", "true")
    get_settings.cache_clear()

    client.post(
        "/api/v1/bays",
        json={
            "code": "BAY-99",
            "name": "Temp Bay",
            "bay_type": "general_service",
            "supported_job_types": ["periodic_service"],
        },
    ).raise_for_status()
    assert len(client.get("/api/v1/bays").json()) == 6

    reset_resp = client.post(
        "/api/v1/admin/reset-demo",
        headers={"X-Admin-Token": "test-admin-secret"},
    )
    assert reset_resp.status_code == 200
    assert reset_resp.json()["counts"]["bays"] == 5
    assert len(client.get("/api/v1/bays").json()) == 5
