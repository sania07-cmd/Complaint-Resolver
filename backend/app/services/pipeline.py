"""The complaint pipeline (steps 2–15 of the flow diagram), demo slice.

Runs synchronously here for simplicity; the full build moves it to a background job
with SSE stage updates. Understanding uses the configured LLM (keyword baseline as
fallback); replies still use templates until Phase 5.
"""
from dataclasses import asdict

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.extract_llm import extract
from app.ai.preprocess import preprocess
from app.ai.reply import draft
from app.ai.retrieval import retrieve
from app.config import settings
from app.db import one
from app.domain.decision import decide
from app.domain.execution import execution_mode
from app.domain.facts import load_customer, load_order
from app.domain.params import load_params
from app.services.actions import execute
from app.services.audit import record

STATUS = {"AUTO_RESOLVE": "RESOLVED", "PENDING_APPROVAL": "PENDING_APPROVAL", "ESCALATE": "ESCALATED"}


def run(db: Session, user: dict, message: str, order_id: str | None) -> str:
    """Create and resolve a complaint ticket, persisting each analysis and action stage."""
    p, now = load_params(), settings.app_now
    cid = user["user_id"]

    # 2 · ticket OPEN
    tid = db.execute(text("""INSERT INTO tickets (customer_id, status, message, created_at, updated_at)
                             VALUES (:c,'OPEN',:m,:now,:now) RETURNING ticket_id"""),
                     {"c": cid, "m": message, "now": now}).scalar()
    db.execute(text("INSERT INTO messages (ticket_id, sender, body, created_at) VALUES (:t,'CUSTOMER',:b,:now)"),
               {"t": tid, "b": message, "now": now})
    record(db, f"customer:{cid}", tid, "TICKET_CREATED", {"order_id": order_id})
    db.execute(text("UPDATE tickets SET status='ANALYZING' WHERE ticket_id=:t"), {"t": tid})

    # 3 · preprocess
    pre = preprocess(message)

    # 5 · verify the order belongs to the logged-in customer (never trust text). Done before
    # extraction so the LLM only ever sees item names from an order the customer owns.
    order = load_order(db, order_id) if order_id else None
    not_owner = bool(order_id and (order is None or order.customer_id != cid))
    if not_owner:
        order = None

    # 4 · extract: LLM when configured, keyword baseline otherwise or on any LLM failure
    ex = extract(pre["text"], pre["injection"], [i.name for i in order.items] if order else None)
    if ex.injection:
        ex.confidence_case = "INJECTION"
    if not_owner:
        ex.confidence_case = "NOT_OWNER"
        record(db, "SYSTEM", tid, "OWNERSHIP_CHECK_FAILED", {"order_id": order_id})
    if order is not None:
        db.execute(text("UPDATE tickets SET order_id=:o WHERE ticket_id=:t"), {"o": order.order_id, "t": tid})
    record(db, "AI", tid, "ANALYSIS_COMPLETED", asdict(ex) | {"pii_masked": pre["pii_masked"]})

    # 8–10 · rules + decision table
    cust = load_customer(db, cid, order.order_id if order else None, now, p.repeat_claim_window_days)
    d = decide(ex, order, cust, p, now)
    dd = d.to_dict()
    record(db, "SYSTEM", tid, "DECISION_MADE", {k: dd[k] for k in ("outcome", "rule_fired", "action", "amount", "approver")})
    db.execute(text("UPDATE tickets SET decision=CAST(:d AS jsonb), decision_rule=:r WHERE ticket_id=:t"),
               {"d": _j(dd), "r": d.rule_fired, "t": tid})

    # 7 · policy citations (version in force at order date)
    at = one(db, "SELECT placed_at FROM orders WHERE order_id=:o", o=order.order_id)["placed_at"] if order else now
    cites = retrieve(db, pre["text"], ex.category, d.rule_fired, at)

    # 11 · execution policy  ·  12 · execute
    mode = execution_mode(d.outcome, d.action, d.amount, settings.cash_refund_execution, settings.auto_cash_refund_cap_inr)
    act_id = None
    if order is not None and d.action not in {"NONE", "INFO", "STATUS_UPDATE"} and not d.action.startswith("DENY"):
        item_id = next((i.order_item_id for i in order.items if i.name == d.item), None) if d.item else None
        act_id = db.execute(text("""INSERT INTO proposed_actions (ticket_id, order_id, order_item_id, action_type, amount_inr,
                                    refund_method, status, execution_mode) VALUES (:t,:o,:i,:a,:amt,:m,:s,:x) RETURNING id"""),
                            {"t": tid, "o": order.order_id, "i": item_id, "a": d.action, "amt": d.amount,
                             "m": d.refund_method, "s": "QUEUED" if mode in {"QUEUED", "SHADOW"} else "PROPOSED", "x": mode}).scalar()
        record(db, "SYSTEM", tid, "ACTION_PROPOSED", {"action": d.action, "amount": d.amount, "execution": mode})
        if mode == "EXECUTE":
            execute(db, act_id, "SYSTEM")

    # 13–15 · reply, update ticket
    status = STATUS[d.outcome]
    if mode in {"QUEUED", "SHADOW"}:
        status = "PENDING_APPROVAL"
    name = one(db, "SELECT first_name FROM users WHERE user_id=:u", u=cid)["first_name"]
    reply = draft(name, dd, mode, cites, tid)
    analysis = asdict(ex) | {"masked_text": pre["text"], "pii_masked": pre["pii_masked"]}
    db.execute(text("""UPDATE tickets SET status=:s, analysis=CAST(:an AS jsonb), decision=CAST(:d AS jsonb),
                       citations=CAST(:c AS jsonb), outcome=:o, decision_rule=:r, approver_role=:ap, execution=:x,
                       reply=:rep, updated_at=:now WHERE ticket_id=:t"""),
               {"s": status, "an": _j(analysis), "d": _j(dd), "c": _j(cites), "o": d.outcome, "r": d.rule_fired,
                "ap": d.approver or ("AGENT" if mode in {"QUEUED", "SHADOW"} else None), "x": mode, "rep": reply,
                "now": now, "t": tid})
    db.execute(text("INSERT INTO messages (ticket_id, sender, body, created_at) VALUES (:t,'AI',:b,:now)"),
               {"t": tid, "b": reply, "now": now})
    record(db, "AI", tid, "RESPONSE_SENT", {"status": status, "citations": [c["id"] for c in cites]})
    db.commit()
    return tid


def _j(o) -> str:
    """Encode structured values as JSON while stringifying date and datetime objects."""
    import json
    return json.dumps(o, default=str)
