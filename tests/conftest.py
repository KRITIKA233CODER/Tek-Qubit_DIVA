"""Shared pytest fixtures providing isolated per-test SQLite databases."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.config import get_settings
from backend.main import app
from database.base import Base
from database.seed.indian_workshop import seed_indian_workshop
from database.session import build_engine, get_db


@pytest.fixture()
def db_engine(tmp_path: Path) -> Generator[Engine, None, None]:
    """Create a fresh SQLite engine with foreign keys enabled per test."""
    db_file = tmp_path / "test_garageos.db"
    engine = build_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    """Provide a SQLAlchemy session bound to the isolated test engine."""
    TestingSession = sessionmaker(
        bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    with TestingSession() as session:
        yield session


@pytest.fixture()
def seeded_session(db_session: Session) -> Session:
    """Provide a database session populated with the deterministic Indian workshop seed."""
    seed_indian_workshop(db_session)
    return db_session


@pytest.fixture()
def client(db_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to an isolated seeded test database."""
    TestingSession = sessionmaker(
        bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    with TestingSession() as seed_db:
        seed_indian_workshop(seed_db)

    def override_get_db() -> Generator[Session, None, None]:
        with TestingSession() as session:
            yield session

    monkeypatch.setenv("GARAGEOS_ENV", "test")
    monkeypatch.setenv("GARAGEOS_ALLOW_DEMO_RESET", "true")
    monkeypatch.setenv("GARAGEOS_ADMIN_TOKEN", "test-admin-secret")
    monkeypatch.setenv("GARAGEOS_AUTO_SEED_ON_STARTUP", "false")
    get_settings.cache_clear()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()
