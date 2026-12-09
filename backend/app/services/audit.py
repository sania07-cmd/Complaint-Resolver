"""Append-only, hash-chained audit log (F16).

hash = sha256(prev_hash + canonical_json(row)). The DB trigger blocks UPDATE/DELETE,
and verify_chain() recomputes every hash so tampering is detectable.
"""
import hashlib
import json
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

GENESIS = "0" * 64
LOCK_KEY = 424242  # advisory lock so concurrent writers keep the chain linear


def _canon(actor: str, ticket_id: str | None, event: str, payload: dict) -> str:
    """Serialize event fields deterministically so the hash is stable across writes."""
    def default(o):
        """Convert date-like values to ISO text and stringify other unsupported values."""
        return o.isoformat() if isinstance(o, (date, datetime)) else str(o)
    return json.dumps({"actor": actor, "ticket_id": ticket_id, "event": event, "payload": payload},
                      sort_keys=True, separators=(",", ":"), default=default)


def _hash(prev: str, body: str) -> str:
    """Hash the previous chain link together with the canonical event body."""
    return hashlib.sha256((prev + body).encode()).hexdigest()


def record(db: Session, actor: str, ticket_id: str | None, event: str, payload: dict) -> None:
    """Append one event while locking the chain head for transaction-safe ordering."""
    db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": LOCK_KEY})
    prev = db.execute(text("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1")).scalar() or GENESIS
    body = _canon(actor, ticket_id, event, payload)
    db.execute(text("""INSERT INTO audit_log (actor, ticket_id, event, payload, prev_hash, hash)
                       VALUES (:a, :t, :e, CAST(:p AS jsonb), :prev, :h)"""),
               {"a": actor, "t": ticket_id, "e": event, "p": json.dumps(json.loads(body)["payload"]),
                "prev": prev, "h": _hash(prev, body)})


def record_raw(cur, actor: str, ticket_id: str | None, event: str, payload: dict) -> None:
    """Append a hash-linked event through the psycopg cursor used by the seeder."""
    cur.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_KEY,))
    cur.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1")
    r = cur.fetchone()
    prev = r[0] if r else GENESIS
    body = _canon(actor, ticket_id, event, payload)
    cur.execute("INSERT INTO audit_log (actor, ticket_id, event, payload, prev_hash, hash) VALUES (%s,%s,%s,%s::jsonb,%s,%s)",
                (actor, ticket_id, event, json.dumps(json.loads(body)["payload"]), prev, _hash(prev, body)))


def verify_chain(db: Session) -> dict:
    """Recompute links in order and report the first broken row or verified chain head."""
    prev, n = GENESIS, 0
    for r in db.execute(text("SELECT id, actor, ticket_id, event, payload, prev_hash, hash FROM audit_log ORDER BY id")):
        body = _canon(r.actor, r.ticket_id, r.event, r.payload)
        if r.prev_hash != prev or _hash(prev, body) != r.hash:
            return {"ok": False, "checked": n, "broken_at_id": r.id}
        prev, n = r.hash, n + 1
    return {"ok": True, "checked": n, "head": prev[:16]}
