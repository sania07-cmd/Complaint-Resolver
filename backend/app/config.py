"""App settings, read from environment variables (see .env.example)."""
from datetime import datetime
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


class Settings(BaseSettings):
    """Environment-backed settings plus fixed demo dates and execution defaults."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://resolver:resolver@localhost:5432/resolver"
    jwt_secret: str = "change-me-in-.env"
    jwt_minutes: int = 120
    demo_password: str = "demo123"

    # The store data was generated with --today 2026-11-04. Every rule takes "now"
    # from here instead of the system clock, so the demo fixtures stay true.
    app_now: datetime = datetime.fromisoformat("2026-11-04T12:00:00+05:30")

    # Execution policy (see brief): AUTO | APPROVAL | SHADOW
    cash_refund_execution: str = "APPROVAL"
    auto_cash_refund_cap_inr: int = 1000


settings = Settings()
