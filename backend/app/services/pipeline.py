"""The complaint pipeline (steps 2–15 of the flow diagram), demo slice.

Runs synchronously here for simplicity; the full build moves it to a background job
with SSE stage updates. Understanding and reply drafting use the configured LLM, with the
keyword baseline and the templates as fallbacks. Python makes every decision.

analyze() and reply_for() write nothing, so the demo pre-warm (services/prewarm.py) can run
exactly the same steps, and therefore build exactly the same prompts, without creating tickets.
"""
import re
from dataclasses import asdict, dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.extract_llm import extract
from app.ai.preprocess import NOT_RECEIVED, preprocess
from app.ai.reply import tracking_text
from app.ai.reply_llm import draft_reply
from app.ai.retrieval import retrieve
from app.config import settings
from app.db import one
from app.domain.decision import Decision, decide
from app.domain.execution import execution_mode
from app.domain.facts import Extraction, OrderFacts, load_customer, load_order
from app.domain.params import load_params
from app.services import attachments
from app.services.actions import execute
from app.services.audit import record

STATUS = {"AUTO_RESOLVE": "RESOLVED", "PENDING_APPROVAL": "PENDING_APPROVAL", "ESCALATE": "ESCALATED",
          "NEEDS_INFO": "AWAITING_CUSTOMER"}
NO_EXECUTION = {"NONE", "INFO", "STATUS_UPDATE", "REQUEST_PHOTO"}


@dataclass
class Analysis:
    """Everything the pipeline works out before it writes anything."""

    pre: dict
    order: OrderFacts | None
    not_owner: bool
    ex: Extraction
    decision: Decision
    cites: list[dict]
    mode: str


def analyze(db: Session, cid: str, message: str, order_id: str | None, has_photo: bool = False) -> Analysis:
    """Steps 3–11 with no writes: preprocess, ownership, understanding, rules, citations, execution mode."""
    p, now = load_params(), settings.app_now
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
    ex.says_not_received = bool(NOT_RECEIVED.search(pre["text"]))
    if ex.injection:
        ex.confidence_case = "INJECTION"
    if not_owner:
        ex.confidence_case = "NOT_OWNER"
    # 8–10 · rules + decision table
    cust = load_customer(db, cid, order.order_id if order else None, now, p.repeat_claim_window_days)
    d = decide(ex, order, cust, p, now, has_photo=has_photo)
    # 7 · policy citations (version in force at order date)
    at = one(db, "SELECT placed_at FROM orders WHERE order_id=:o", o=order.order_id)["placed_at"] if order else now
    cites = retrieve(db, pre["text"], ex.category, d.rule_fired, at)
    # 11 · execution policy
    mode = execution_mode(d.outcome, d.action, d.amount, settings.cash_refund_execution, settings.auto_cash_refund_cap_inr)
    return Analysis(pre, order, not_owner, ex, d, cites, mode)


def reply_for(db: Session, cid: str, a: Analysis, ticket_id: str) -> tuple[str, dict]:
    """Step 13: LLM draft checked by code, or the template. Injection/ownership cases: template only."""
    name = one(db, "SELECT first_name FROM users WHERE user_id=:u", u=cid)["first_name"]
    tracking = tracking_text(a.order, settings.app_now) if a.order and a.ex.category == "DELIVERY" else None
    return draft_reply(name, a.decision.to_dict(), a.mode, a.cites, ticket_id, a.pre["text"],
                       use_llm=not (a.ex.injection or a.not_owner), tracking=tracking)


def run(db: Session, user: dict, message: str, order_id: str | None, photo: tuple[bytes, str, str | None] | None = None) -> str:
    """Create and resolve a complaint ticket, persisting each analysis and action stage.

    photo: (bytes, content type, file name), already checked by attachments.decode."""
    now = settings.app_now
    cid = user["user_id"]

    # 2 · ticket OPEN
    tid = db.execute(text("""INSERT INTO tickets (customer_id, status, message, created_at, updated_at)
                             VALUES (:c,'OPEN',:m,:now,:now) RETURNING ticket_id"""),
                     {"c": cid, "m": message, "now": now}).scalar()
    mid = db.execute(text("INSERT INTO messages (ticket_id, sender, body, created_at) VALUES (:t,'CUSTOMER',:b,:now) RETURNING id"),
                     {"t": tid, "b": message, "now": now}).scalar()
    record(db, f"customer:{cid}", tid, "TICKET_CREATED", {"order_id": order_id})
    if photo:
        _attach(db, cid, tid, mid, photo)
    db.execute(text("UPDATE tickets SET status='ANALYZING' WHERE ticket_id=:t"), {"t": tid})
    _resolve(db, tid, cid, order_id, analyze(db, cid, message, order_id, has_photo=bool(photo)))
    db.commit()
    return tid


def _resolve(db: Session, tid: str, cid: str, order_id: str | None, a: Analysis) -> None:
    """Steps 6–15 on an existing ticket: record the analysis and decision, act, reply. No commit."""
    now = settings.app_now
    pre, order, ex, d, cites, mode = a.pre, a.order, a.ex, a.decision, a.cites, a.mode
    if a.not_owner:
        record(db, "SYSTEM", tid, "OWNERSHIP_CHECK_FAILED", {"order_id": order_id})
    if order is not None:
        db.execute(text("UPDATE tickets SET order_id=:o WHERE ticket_id=:t"), {"o": order.order_id, "t": tid})
    record(db, "AI", tid, "ANALYSIS_COMPLETED", asdict(ex) | {"pii_masked": pre["pii_masked"]})

    dd = d.to_dict()
    record(db, "SYSTEM", tid, "DECISION_MADE", {k: dd[k] for k in ("outcome", "rule_fired", "action", "amount", "approver")})
    db.execute(text("UPDATE tickets SET decision=CAST(:d AS jsonb), decision_rule=:r WHERE ticket_id=:t"),
               {"d": _j(dd), "r": d.rule_fired, "t": tid})

    # 12 · execute
    if order is not None and d.action not in NO_EXECUTION and not d.action.startswith("DENY"):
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
    reply, reply_meta = reply_for(db, cid, a, tid)
    analysis = asdict(ex) | {"masked_text": pre["text"], "pii_masked": pre["pii_masked"], "reply": reply_meta}
    db.execute(text("""UPDATE tickets SET status=:s, analysis=CAST(:an AS jsonb), decision=CAST(:d AS jsonb),
                       citations=CAST(:c AS jsonb), outcome=:o, decision_rule=:r, approver_role=:ap, execution=:x,
                       reply=:rep, updated_at=:now WHERE ticket_id=:t"""),
               {"s": status, "an": _j(analysis), "d": _j(dd), "c": _j(cites), "o": d.outcome, "r": d.rule_fired,
                "ap": d.approver or (("ADMIN" if d.amount > load_params().agent_approval_cap_inr else "AGENT") if mode in {"QUEUED", "SHADOW"} else None), "x": mode, "rep": reply,
                "now": now, "t": tid})
    db.execute(text("INSERT INTO messages (ticket_id, sender, body, created_at) VALUES (:t,'AI',:b,:now)"),
               {"t": tid, "b": reply, "now": now})
    record(db, "AI", tid, "RESPONSE_SENT", {"status": status, "citations": [c["id"] for c in cites],
                                            "reply_source": reply_meta.get("source"),
                                            "reply_fallback_reason": reply_meta.get("reason")})


SMALL_TALK = re.compile(r"^\s*(ok(ay)?|k|thanks?( you)?( so much)?|thank u|thx|ty|great|cool|nice|got it|fine|perfect|done|"
                        r"theek hai|thik hai|shukriya|dhanyavaad|accha|acha)\s*[!.]*\s*$", re.I)
HUMAN_OWNED = {"PENDING_APPROVAL": "the team member confirming it", "ESCALATED": "the specialist looking into it"}


def _attach(db: Session, cid: str, tid: str, message_id: int, photo: tuple[bytes, str, str | None]) -> int:
    data, ctype, name = photo
    aid = attachments.save(db, tid, message_id, data, ctype, name)
    record(db, f"customer:{cid}", tid, "PHOTO_ATTACHED", {"attachment_id": aid, "bytes": len(data), "type": ctype})
    return aid


def follow_up(db: Session, user: dict, tid: str, message: str, photo: tuple[bytes, str, str | None] | None = None) -> None:
    """The customer replies in the ticket's thread.

    - A person already owns the ticket (waiting for approval, or with a specialist): the message joins the
      thread for them and ResolveIQ says so. The decision does not change.
    - Waiting for a photo of the damage and one is attached: the original complaint is decided again, now
      with the photo, so it goes to a person who checks it. Without a photo, ResolveIQ asks again.
    - "thanks" / "ok": a short acknowledgement.
    - Otherwise the ticket was settled automatically, so the follow-up runs through the same pipeline on the
      same order ("it says delivered but mila hi nahi" goes to a specialist). The usual guards still apply:
      one refund per order, one delay voucher per order, approval for cash.
    """
    now, cid = settings.app_now, user["user_id"]
    t = one(db, "SELECT * FROM tickets WHERE ticket_id=:t AND customer_id=:c FOR UPDATE", t=tid, c=cid)
    if t is None:
        raise LookupError(tid)
    mid = db.execute(text("INSERT INTO messages (ticket_id, sender, body, created_at) VALUES (:t,'CUSTOMER',:b,:now) RETURNING id"),
                     {"t": tid, "b": message, "now": now}).scalar()
    record(db, f"customer:{cid}", tid, "CUSTOMER_FOLLOW_UP", {"status": t["status"], "photo": bool(photo)})
    if photo:
        _attach(db, cid, tid, mid, photo)

    def say(body: str) -> None:
        db.execute(text("INSERT INTO messages (ticket_id, sender, body, created_at) VALUES (:t,'AI',:b,:now)"),
                   {"t": tid, "b": body, "now": now})
        db.execute(text("UPDATE tickets SET updated_at=:now WHERE ticket_id=:t"), {"now": now, "t": tid})
        record(db, "AI", tid, "RESPONSE_SENT", {"status": t["status"], "follow_up": True, "reply_source": "template"})

    name = user.get("first_name") or "there"
    if t["status"] in HUMAN_OWNED:
        what = "your photo" if photo and not message else "this"
        say(f"Thanks, {name}. I've added {what} to your ticket, and {HUMAN_OWNED[t['status']]} will see it. "
            f"We'll reply here.")
    elif t["status"] == "AWAITING_CUSTOMER" and photo:
        _resolve(db, tid, cid, t["order_id"], analyze(db, cid, t["message"], t["order_id"], has_photo=True))
    elif t["status"] == "AWAITING_CUSTOMER" and (not message or SMALL_TALK.match(message)):
        say(f"No problem, {name}. To check the damage I need a clear photo of it. Tap the camera button below to "
            f"attach one, and a team member will review it.")
    elif SMALL_TALK.match(message):
        say(f"You're welcome, {name}! If anything else comes up with this order, just message here.")
    else:
        _resolve(db, tid, cid, t["order_id"], analyze(db, cid, message, t["order_id"],
                                                     has_photo=attachments.count(db, tid) > 0))
    db.commit()


def _j(o) -> str:
    """Encode structured values as JSON while stringifying date and datetime objects."""
    import json
    return json.dumps(o, default=str)
