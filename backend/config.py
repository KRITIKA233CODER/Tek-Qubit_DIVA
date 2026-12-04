"""Application settings and India-first timezone utilities."""

from datetime import date, datetime, time
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for GARAGEOS Phase 1."""

    model_config = SettingsConfigDict(
        env_prefix="GARAGEOS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "demo"
    database_url: str = "sqlite:///./garageos.db"
    allow_demo_reset: bool = True
    admin_token: str = "garageos-demo-admin-token"
    timezone: str = "Asia/Kolkata"
    demo_date: str = "2026-11-28"
    auto_seed_on_startup: bool = True

    # Phase 2: Event Intelligence LLM Adapter Configuration
    llm_provider: str = "mock"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str | None = None
    llm_base_url: str = "https://api.openai.com/v1"
    llm_timeout_seconds: float = 20.0

    @property
    def tz(self) -> ZoneInfo:
        """Return configured workshop ZoneInfo (Asia/Kolkata)."""
        return ZoneInfo(self.timezone)

    @property
    def operational_date(self) -> date:
        """Return deterministic demo operational date."""
        return date.fromisoformat(self.demo_date)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


def ist_dt(op_date: date, hh_mm: str, tz_name: str = "Asia/Kolkata") -> datetime:
    """Construct an explicit timezone-aware datetime in Asia/Kolkata."""
    hour_str, minute_str = hh_mm.split(":")
    return datetime.combine(
        op_date,
        time(hour=int(hour_str), minute=int(minute_str)),
        tzinfo=ZoneInfo(tz_name),
    )
