"""Demo cache: the same prompt to the same model returns the stored answer instead of a new call.

Why: a live demo must be fast and must not change between rehearsal and stage. With temperature 0
the model would answer the same anyway; the cache just skips the wait (and the rate limits).
Only successful replies are stored. Results served from here carry cached=True, which the ticket
view shows, so nothing is hidden. If the database is unavailable the cache is skipped silently.
"""
import hashlib
import json
import time
from dataclasses import asdict

from sqlalchemy import text

from app.ai.llm.base import LLMClient, LLMResult

_down_until = 0.0     # after a DB error, skip the cache for a minute instead of failing every call


def _key(provider: str, model: str, kind: str, *parts) -> str:
    raw = json.dumps([provider, model, kind, *parts], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def _get(key: str) -> dict | None:
    global _down_until
    if time.monotonic() < _down_until:
        return None
    try:
        from app.db import SessionLocal
        with SessionLocal() as db:
            return db.execute(text("SELECT response FROM llm_cache WHERE key=:k"), {"k": key}).scalar()
    except Exception:
        _down_until = time.monotonic() + 60
        return None


def _put(key: str, provider: str, model: str, kind: str, res: LLMResult) -> None:
    global _down_until
    if time.monotonic() < _down_until:
        return
    try:
        from app.db import SessionLocal
        with SessionLocal() as db:
            db.execute(text("""INSERT INTO llm_cache (key, provider, model, kind, response)
                               VALUES (:k, :p, :m, :kind, CAST(:r AS jsonb)) ON CONFLICT (key) DO NOTHING"""),
                       {"k": key, "p": provider, "m": model, "kind": kind, "r": json.dumps(asdict(res))})
            db.commit()
    except Exception:
        _down_until = time.monotonic() + 60


def count(db) -> int:
    """Number of cached answers (for the Settings page)."""
    try:
        return db.execute(text("SELECT count(*) FROM llm_cache")).scalar() or 0
    except Exception:
        db.rollback()
        return 0


def clear(db) -> int:
    """Delete every cached answer; returns how many were removed."""
    n = db.execute(text("DELETE FROM llm_cache")).rowcount
    db.commit()
    return n


class CachedClient:
    """Wraps any LLMClient. Same interface; looks up the cache before calling the model."""

    def __init__(self, inner: LLMClient):
        self.inner = inner
        self.provider, self.model = inner.provider, inner.model

    def __repr__(self) -> str:
        return f"CachedClient({self.inner!r})"

    def _cached(self, kind: str, call, *parts) -> LLMResult:
        key = _key(self.provider, self.model, kind, *parts)
        hit = _get(key)
        if isinstance(hit, dict):
            try:
                return LLMResult(**(hit | {"cached": True}))
            except TypeError:
                pass                      # stored by an older version: ignore and call again
        res = call()
        if res.text.strip():
            _put(key, self.provider, self.model, kind, res)
        return res

    def complete_json(self, system: str, user: str, schema: dict, name: str = "result") -> LLMResult:
        return self._cached("json", lambda: self.inner.complete_json(system, user, schema, name), system, user, schema)

    def complete_text(self, system: str, user: str) -> LLMResult:
        return self._cached("text", lambda: self.inner.complete_text(system, user), system, user)
