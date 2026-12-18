"""Active LLM configuration and client.

Effective config = .env defaults, overridden by what an admin saved in Settings (app_settings
table, loaded at startup). Returns None when the LLM is off or incomplete, in which case the
pipeline uses the keyword baseline exactly as before.

API keys:
- A key typed in Settings is held in this process's memory only: never stored, logged or returned.
- The .env key is only sent to the provider/host it was configured for. If an admin points the
  app at a different provider or URL, it needs its own key; the .env key is not forwarded.
"""
from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.llm.base import LLMClient
from app.ai.llm.cache import CachedClient
from app.ai.llm.openai_compat import OpenAICompatibleClient
from app.config import settings

OPENROUTER_URL = "https://openrouter.ai/api/v1"
PROVIDERS = ("openrouter", "openai_compatible", "none")
OFF = {"", "none", "off", "baseline"}
SETTINGS_KEY = "llm"

_overrides: dict = {}            # provider / model / base_url saved from the Settings page
_session_key: str | None = None  # key typed in Settings; memory only


def _norm_provider(p: str) -> str:
    p = (p or "").strip().lower()
    return "none" if p in OFF else p


def _url(provider: str, base_url: str) -> str:
    return (base_url or (OPENROUTER_URL if provider == "openrouter" else "")).rstrip("/")


def _env() -> dict:
    p = _norm_provider(settings.llm_provider)
    return {"provider": p, "model": settings.llm_model.strip(), "base_url": _url(p, settings.llm_base_url.strip())}


def effective() -> dict:
    """Provider, model, base_url, and which key would be used (the key itself stays internal)."""
    env = _env()
    cfg = env | {k: v for k, v in _overrides.items() if v is not None}
    cfg["provider"] = _norm_provider(cfg["provider"])
    cfg["base_url"] = _url(cfg["provider"], cfg.get("base_url") or "")
    same_target = (cfg["provider"], cfg["base_url"]) == (env["provider"], env["base_url"])
    if _session_key:
        cfg["key"], cfg["key_source"] = _session_key, "settings"
    elif settings.llm_api_key and same_target:
        cfg["key"], cfg["key_source"] = settings.llm_api_key, "env"
    else:
        cfg["key"], cfg["key_source"] = "", None
    return cfg


def _status(cfg: dict) -> tuple[bool, str]:
    p = cfg["provider"]
    if p == "none":
        return False, "LLM off: using keyword baseline"
    if p not in PROVIDERS:
        return False, f"unknown provider {p!r}"
    if not cfg["model"]:
        return False, "model not set"
    if not cfg["base_url"]:
        return False, "base URL not set"
    if p == "openrouter" and not cfg["key"]:
        return False, "API key not set"
    return True, "configured"


def describe() -> dict:
    """Safe summary for /health and Settings. Shows only the key's last 4 characters."""
    cfg = effective()
    ok, why = _status(cfg)
    k = cfg["key"]
    return {"provider": cfg["provider"], "model": cfg["model"] or None, "base_url": cfg["base_url"] or None,
            "configured": ok, "status": why, "key_source": cfg["key_source"],
            "key_hint": f"…{k[-4:]}" if len(k) >= 8 else ("set" if k else None),
            "env_default": _env(), "overridden": bool(_overrides)}


def get_llm() -> LLMClient | None:
    """The client for the current config, or None (use the baseline)."""
    cfg = effective()
    if not _status(cfg)[0]:
        return None
    client = _build(cfg["provider"], cfg["model"], cfg["key"], cfg["base_url"], settings.llm_timeout_s,
                  settings.llm_temperature, settings.llm_max_tokens, settings.openrouter_app_name,
                  settings.openrouter_referer)
    return CachedClient(client) if settings.llm_cache else client


@lru_cache(maxsize=4)
def _build(provider, model, key, base_url, timeout, temperature, max_tokens, app_name, referer) -> LLMClient:
    """Cached per config so HTTP connections are reused; a config change builds a new client."""
    headers = {}
    if provider == "openrouter":
        if app_name:
            headers["X-Title"] = app_name
        if referer:
            headers["HTTP-Referer"] = referer
    return OpenAICompatibleClient(provider=provider, base_url=base_url, model=model, api_key=key,
                                  timeout_s=timeout, temperature=temperature, max_tokens=max_tokens, headers=headers)


# ---- changes from the Settings page -------------------------------------------------------

def update(provider: str, model: str, base_url: str, api_key: str | None = None, clear_key: bool = False) -> dict:
    """Validate and apply a new config in memory. Returns the non-secret part to persist."""
    global _overrides, _session_key
    provider = _norm_provider(provider)
    if provider not in PROVIDERS:
        raise ValueError(f"provider must be one of {PROVIDERS}")
    base_url = (base_url or "").strip()
    if base_url and not base_url.startswith(("http://", "https://")):
        raise ValueError("base URL must start with http:// or https://")
    before = effective()
    new = {"provider": provider, "model": (model or "").strip(), "base_url": base_url}
    _overrides = new
    after = effective()
    # A key typed for one host must never follow the config to another host.
    if clear_key or (before["provider"], before["base_url"]) != (after["provider"], after["base_url"]):
        _session_key = None
    if api_key and api_key.strip():
        _session_key = api_key.strip()
    return new


def reset() -> None:
    """Back to .env defaults (used by tests and the 'Reset to .env' button)."""
    global _overrides, _session_key
    _overrides, _session_key = {}, None


def save(db: Session, value: dict, actor: str) -> None:
    """Persist the non-secret config so it survives a restart."""
    import json
    db.execute(text("""INSERT INTO app_settings (key, value, updated_by) VALUES (:k, CAST(:v AS jsonb), :a)
                       ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_by=EXCLUDED.updated_by,
                       updated_at=now()"""), {"k": SETTINGS_KEY, "v": json.dumps(value), "a": actor})


def delete_saved(db: Session) -> None:
    db.execute(text("DELETE FROM app_settings WHERE key=:k"), {"k": SETTINGS_KEY})


def load_saved(db: Session) -> None:
    """Called at startup. Silently does nothing if the table doesn't exist yet."""
    global _overrides
    try:
        v = db.execute(text("SELECT value FROM app_settings WHERE key=:k"), {"k": SETTINGS_KEY}).scalar()
    except Exception:
        db.rollback()
        return
    if isinstance(v, dict):
        _overrides = {k: v.get(k) for k in ("provider", "model", "base_url")}


# ---- which models the provider offers (Settings → Load models) -------------------------------

def list_models(provider: str, base_url: str = "", api_key: str | None = None) -> list[dict]:
    """Ask the provider's /models endpoint which models this key can use. Same key rules as everywhere:
    a key typed with the request, else this page's key for the current target, else the .env key only for
    the .env target. Returns [{id, free}] sorted; raises LLMError with a readable reason."""
    import httpx

    from app.ai.llm.base import LLMError
    provider = _norm_provider(provider)
    if provider == "none":
        raise LLMError("LLM is off: pick a provider first")
    if provider not in PROVIDERS:
        raise LLMError(f"unknown provider {provider!r}")
    url = _url(provider, base_url.strip())
    if not url.startswith(("http://", "https://")):
        raise LLMError("base URL must start with http:// or https://")
    cur, env = effective(), _env()
    key = (api_key or "").strip()
    if not key and (provider, url) == (cur["provider"], cur["base_url"]):
        key = cur["key"]
    elif not key and (provider, url) == (env["provider"], env["base_url"]):
        key = settings.llm_api_key
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        r = httpx.get(f"{url}/models", headers=headers, timeout=20)
    except httpx.HTTPError as e:
        raise LLMError(f"could not reach {url}: {type(e).__name__}") from None
    if r.status_code in (401, 403):
        raise LLMError(f"HTTP {r.status_code}: the provider refused the key (missing or wrong API key?)")
    if r.status_code != 200:
        raise LLMError(f"HTTP {r.status_code} from {url}/models")
    try:
        data = r.json().get("data") or r.json().get("models") or []
    except ValueError:
        raise LLMError("the provider's /models reply was not JSON") from None
    out = []
    for m in data:
        mid = m.get("id") or m.get("name") if isinstance(m, dict) else None
        if not mid:
            continue
        price = (m.get("pricing") or {}).get("prompt") if isinstance(m.get("pricing"), dict) else None
        out.append({"id": str(mid), "free": str(mid).endswith(":free") or price in ("0", 0)})
    return sorted(out, key=lambda x: x["id"].lower())[:2000]
