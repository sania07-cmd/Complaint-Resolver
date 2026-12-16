"""App settings, read from environment variables (see .env.example)."""
from datetime import datetime
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


class Settings(BaseSettings):
    """Environment-backed settings plus fixed demo dates and execution defaults."""

    # Reads the project-root .env (shared with Docker Compose), then backend/.env, which wins on
    # conflicts. Real environment variables beat both. Absolute paths, so the working folder doesn't matter.
    model_config = SettingsConfigDict(env_file=(BASE_DIR.parent / ".env", BASE_DIR / ".env"), extra="ignore")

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

    # LLM (message understanding). OpenRouter by default; any OpenAI-compatible API works.
    # With no key/model the pipeline uses the keyword baseline, exactly as before.
    llm_provider: str = "openrouter"        # openrouter | openai_compatible | none
    llm_model: str = ""                     # OpenRouter id, e.g. "vendor/model-name"
    llm_api_key: str = ""
    llm_base_url: str = ""                  # blank = https://openrouter.ai/api/v1 for openrouter
    llm_timeout_s: float = 15
    llm_temperature: float = 0
    llm_max_tokens: int = 400
    openrouter_app_name: str = "ResolveIQ demo"   # optional X-Title header
    openrouter_referer: str = ""                  # optional HTTP-Referer header
    llm_reply_enabled: bool = True          # LLM drafts the reply (checked by code); else templates only
    llm_cache: bool = True                  # reuse answers for identical prompts (fast, repeatable demos)


settings = Settings()
