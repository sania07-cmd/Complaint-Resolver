"""The only code that changes orders, refunds and vouchers (step 12).

Row lock on the order + idempotency key + the DB's partial unique index mean
two clicks or two follow-ups can never create two refunds.
"""
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import one
from app.services.audit import record

REASON = {"R1": "DEFECTIVE", "R2": "DAMAGED", "R3": "WRONG_ITEM", "R4": "CHANGE_OF_MIND", "R7": "DUPLICATE_CHARGE",
          "R8": "CANCELLED", "R9": "LOST_PACKAGE"}


def execute(db: Session, action_id: int, actor: str) -> dict:
    """Run a proposed order action idempotently and return the recorded execution result."""
    a = one(db, "SELECT * FROM proposed_actions WHERE id=:i FOR UPDATE", i=action_id)
    if a is None or a["status"] == "EXECUTED":
        return {"executed": False, "why": "already executed or missing"}
    t = one(db, "SELECT * FROM tickets WHERE ticket_id=:t", t=a["ticket_id"])
    db.execute(text("SELECT 1 FROM orders WHERE order_id=:o FOR UPDATE"), {"o": a["order_id"]})
    kind, amount, order_id = a["action_type"], a["amount_inr"], a["order_id"]
    trace = (t["decision"] or {}).get("trace", [])
    rule = next((g["rule"] for g in trace if g["gate"].startswith("Rules evaluated")), t["decision_rule"])
    result: dict = {"executed": True, "action": kind}

    if kind in {"REFUND", "REFUND+VOUCHER"} or (kind == "CANCEL" and amount > 0):
        method = (a["refund_method"] or "ORIGINAL_METHOD").split("|")[0]
        rid = f"RF-{db.execute(text('SELECT nextval(:s)'), {'s': 'refund_seq'}).scalar()}"
        key = f"{a['ticket_id']}:{kind}:{order_id}:{a['order_item_id'] or 'ORDER'}"
        try:
            with db.begin_nested():
                db.execute(text("""INSERT INTO refunds (refund_id, order_id, order_item_id, amount_inr, reason, method,
                                   status, created_by, idempotency_key, created_at)
                                   VALUES (:r,:o,:i,:a,:why,:m,'PROCESSING',:by,:k,:now)"""),
                           {"r": rid, "o": order_id, "i": a["order_item_id"], "a": amount, "why": REASON.get(rule, "OTHER"),
                            "m": method, "by": actor, "k": key, "now": settings.app_now})
            result["refund_id"] = rid
        except IntegrityError:
            result.update(executed=False, why="a live refund already exists for this order (R11 database constraint)")
            record(db, actor, a["ticket_id"], "ACTION_BLOCKED_BY_CONSTRAINT", {"action_id": action_id})
            return result
    if kind in {"VOUCHER", "REFUND+VOUCHER"}:
        vid = f"V-{order_id}"
        db.execute(text("""INSERT INTO vouchers (voucher_id, customer_id, order_id, amount_inr) VALUES (:v,:c,:o,100)
                           ON CONFLICT (order_id) DO NOTHING"""), {"v": vid, "c": t["customer_id"], "o": order_id})
        result["voucher_id"] = vid
    if kind == "CANCEL":
        db.execute(text("""UPDATE orders SET status='CANCELLED', cancelled_at=:now, cancellation_reason='CUSTOMER_REQUEST'
                           WHERE order_id=:o"""), {"o": order_id, "now": settings.app_now})
    if kind == "REPLACEMENT":
        result["replacement"] = f"replacement order + free pickup booked (simulated) for {order_id}"

    db.execute(text("UPDATE proposed_actions SET status='EXECUTED', decided_by=:by, decided_at=now() WHERE id=:i"),
               {"by": actor, "i": action_id})
    record(db, actor, a["ticket_id"], "ACTION_EXECUTED", result | {"amount": amount})
    return result
