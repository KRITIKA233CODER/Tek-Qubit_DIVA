"""Integration tests for real-time WebSocket, authentication, and technician app actions."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.main import app
from database.models import Assignment, Job, ScheduleVersion, Technician, Workshop
from database.session import get_db

client = TestClient(app)


def test_auth_login_and_demo_users():
    """Verify login and demo user listing for manager, technician, and admin."""
    # List demo users
    res = client.get("/api/v1/auth/users")
    assert res.status_code == 200
    users = res.json()
    assert len(users) >= 3
    roles = {u["role"] for u in users}
    assert "manager" in roles
    assert "technician" in roles

    # Login as manager
    res_mgr = client.post("/api/v1/auth/login", json={"role": "manager", "username": "manager"})
    assert res_mgr.status_code == 200
    mgr_data = res_mgr.json()
    assert mgr_data["user"]["role"] == "manager"
    assert "access_token" in mgr_data

    # Login as technician
    tech_user = next(u for u in users if u["role"] == "technician")
    res_tech = client.post(
        "/api/v1/auth/login",
        json={"role": "technician", "technician_id": tech_user["technician_id"]},
    )
    assert res_tech.status_code == 200
    tech_data = res_tech.json()
    assert tech_data["user"]["role"] == "technician"
    assert tech_data["user"]["technician_id"] == tech_user["technician_id"]


def test_technician_timetable_and_job_lifecycle():
    """Verify technician timetable query and job execution state machine (start -> pause -> resume -> complete)."""
    # 1. Fetch technician list to get first tech
    res_users = client.get("/api/v1/auth/users")
    tech_user = next(u for u in res_users.json() if u["role"] == "technician")
    tech_id = tech_user["technician_id"]

    # 2. Get timetable
    res_tt = client.get(f"/api/v1/technicians/{tech_id}/timetable")
    assert res_tt.status_code == 200
    tt = res_tt.json()
    assert tt["technician_id"] == tech_id
    assert "items" in tt
    assert len(tt["items"]) >= 1

    first_item = tt["items"][0]
    job_id = first_item["job_id"]
    job_code = first_item["job_code"]

    # 3. Start Job
    res_start = client.post(
        f"/api/v1/technicians/{tech_id}/jobs/{job_id}/start",
        json={"notes": "Starting service"},
    )
    assert res_start.status_code == 200
    assert "started successfully" in res_start.json()["message"]

    # Verify updated state in job read
    job_check = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job_check["reported_state"] == "in_progress"

    # 4. Pause Job
    res_pause = client.post(
        f"/api/v1/technicians/{tech_id}/jobs/{job_id}/pause",
        json={"pause_reason": "waiting_for_part", "notes": "Need gasket"},
    )
    assert res_pause.status_code == 200
    job_check = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job_check["reported_state"] == "paused"

    # 5. Resume Job
    res_resume = client.post(
        f"/api/v1/technicians/{tech_id}/jobs/{job_id}/resume",
        json={"notes": "Gasket received, resuming"},
    )
    assert res_resume.status_code == 200
    job_check = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job_check["reported_state"] == "in_progress"

    # 6. Complete Job
    res_complete = client.post(
        f"/api/v1/technicians/{tech_id}/jobs/{job_id}/complete",
        json={"notes": "All checks passed"},
    )
    assert res_complete.status_code == 200
    job_check = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job_check["reported_state"] == "completed"


def test_technician_report_issue_and_part_request():
    """Verify technician issue reporting and part request dispatch."""
    res_users = client.get("/api/v1/auth/users")
    tech_user = next(u for u in res_users.json() if u["role"] == "technician")
    tech_id = tech_user["technician_id"]

    # Part request
    parts = client.get("/api/v1/parts").json()
    assert len(parts) > 0
    part = parts[0]

    res_req = client.post(
        f"/api/v1/technicians/{tech_id}/jobs/dummy_job/request-part",
        json={"part_id": part["id"], "quantity": 1, "urgency": "high", "notes": "Need urgently"},
    )
    assert res_req.status_code == 200

    # Report disruption issue
    res_issue = client.post(
        f"/api/v1/technicians/{tech_id}/report-issue",
        json={
            "issue_type": "part_delayed",
            "description": "Oil filter delivery delayed by 45 mins",
            "estimated_delay_min": 45,
        },
    )
    assert res_issue.status_code == 200
    data = res_issue.json()
    assert data["status"] == "ok"
    assert "event_id" in data


def test_websocket_connection_and_heartbeat():
    """Verify WebSocket /ws/events connection and ping/pong."""
    with client.websocket_connect("/ws/events") as websocket:
        init_msg = websocket.receive_json()
        assert init_msg["type"] == "connection.established"
        assert init_msg["data"]["status"] == "connected"

        # Send heartbeat ping
        websocket.send_text("ping")
        pong = websocket.receive_json()
        assert pong["type"] == "pong"
