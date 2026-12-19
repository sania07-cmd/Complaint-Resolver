"""HTTP API. Routers stay thin: they check roles and call services."""
import csv

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.llm import describe as llm_describe
from app.ai.llm import factory as llm_factory
from app.config import DATA_DIR, settings
from app.db import get_db, one, rows
from app.ai.reply import tracking_text
from app.domain.facts import load_order
from app.domain.params import load_params
from app.security import check_password, current_user, make_token, require_role
from app.ai.llm import cache as llm_cache
from app.services import attachments, evaluation, pipeline, prewarm
from app.services.actions import execute
from app.services.audit import record, verify_chain

router = APIRouter(prefix="/api")
STAFF = ("AGENT", "ADMIN")


class LoginIn(BaseModel):
    """Credentials submitted to the login endpoint."""

    email: str
    password: str


class PhotoIn(BaseModel):
    """One photo as base64 (or a data: URL). Its type is checked from the bytes, not from these fields."""

    data_b64: str = Field(max_length=7_100_000)
    name: str | None = Field(default=None, max_length=200)


def _photo(p: PhotoIn | None) -> tuple[bytes, str, str | None] | None:
    if p is None:
        return None
    try:
        data, ctype = attachments.decode(p.data_b64)
    except attachments.BadPhoto as e:
        raise HTTPException(400, str(e))
    return data, ctype, p.name


class TicketIn(BaseModel):
    """Complaint text, optional customer-selected order identifier, and an optional photo."""

    message: str = Field(min_length=1, max_length=4000)
    order_id: str | None = None
    photo: PhotoIn | None = None


class LLMConfigIn(BaseModel):
    """New LLM settings from the admin Settings page. api_key is optional and never stored."""

    provider: str = Field(max_length=40)
    model: str = Field(default="", max_length=200)
    base_url: str = Field(default="", max_length=300)
    api_key: str | None = Field(default=None, max_length=500)
    clear_key: bool = False


class RejectIn(BaseModel):
    """Required explanation attached to a staff rejection."""

    reason: str = Field(min_length=3)


@router.get("/health")
def health(db: Session = Depends(get_db)):
    """Check database connectivity and expose the fixed demo clock and refund mode."""
    db.execute(text("SELECT 1"))
    p = load_params()
    return {"ok": True, "now": settings.app_now, "cash_refund_execution": settings.cash_refund_execution,
            "llm": llm_describe(), "agent_approval_cap_inr": p.agent_approval_cap_inr, "auto_refund_cap_inr": p.auto_refund_cap_inr}


@router.get("/demo-accounts")
def demo_accounts():
    """Return unique demo customer accounts, staff shortcuts, and the shared demo password."""
    seen, out = set(), []
    for r in csv.DictReader((DATA_DIR / "store" / "demo_accounts.csv").open(encoding="utf-8")):
        if r["email"] in seen:
            continue
        seen.add(r["email"])
        out.append({"name": r["name"], "email": r["email"], "scenario": r["scenario"], "sample_message": r["sample_message"],
                    "orders": r["orders"]})
    staff = [{"name": "Rahul Verma (agent)", "email": "rahul@staff.example", "scenario": f"Support agent · approves up to ₹{load_params().agent_approval_cap_inr:,}"},
             {"name": "Meera (admin)", "email": "meera@staff.example", "scenario": "Admin · approves any amount · audit"}]
    return {"customers": out, "staff": staff, "password": settings.demo_password}


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    """Authenticate by email/password and return a signed token with public user details."""
    u = one(db, "SELECT * FROM users WHERE email=:e", e=body.email.strip().lower())
    if not u or not check_password(body.password, u["password_hash"]):
        raise HTTPException(401, "Wrong email or password")
    user = {k: u[k] for k in ("user_id", "role", "first_name", "last_name", "email")}
    return {"token": make_token(u), "user": user}


@router.get("/me")
def me(user=Depends(current_user)):
    """Return the public account details for the bearer token's authenticated user."""
    return user


@router.get("/orders")
def my_orders(user=Depends(require_role("CUSTOMER")), db: Session = Depends(get_db)):
    """List the signed-in customer's recent orders and concise shipment/item summaries."""
    orders = rows(db, """SELECT o.order_id, o.status, o.total_amount_inr, o.payment_mode, o.placed_at, o.delivered_at,
                         o.promised_by, s.status AS shipment_status, s.last_scan_location,
                         (SELECT string_agg(name || CASE WHEN qty>1 THEN ' ×'||qty ELSE '' END, ', ' ORDER BY order_item_id)
                            FROM order_items WHERE order_id=o.order_id) AS items
                         FROM orders o LEFT JOIN shipments s USING (order_id)
                         WHERE o.customer_id=:c ORDER BY o.placed_at DESC LIMIT 15""", c=user["user_id"])
    return orders


@router.post("/tickets")
def create_ticket(body: TicketIn, user=Depends(require_role("CUSTOMER")), db: Session = Depends(get_db)):
    """Run the complaint pipeline for a customer and return the resulting ticket details."""
    try:
        tid = pipeline.run(db, user, body.message, body.order_id, _photo(body.photo))
    except attachments.BadPhoto as e:
        db.rollback()
        raise HTTPException(400, str(e))
    return get_ticket(tid, user, db)


@router.get("/tickets")
def list_tickets(status: str | None = None, user=Depends(current_user), db: Session = Depends(get_db)):
    """List matching tickets, restricting customer accounts to their own records."""
    where, params = [], {}
    if user["role"] == "CUSTOMER":
        where.append("t.customer_id=:c"); params["c"] = user["user_id"]
    if status:
        where.append("t.status = ANY(:st)"); params["st"] = status.split(",")
    sql = f"""SELECT t.ticket_id, t.customer_id, u.first_name || ' ' || u.last_name AS customer, t.order_id, t.status,
              t.outcome, t.decision_rule, t.approver_role, t.execution, t.message, t.created_at,
              t.analysis->>'category' AS category, t.analysis->>'priority' AS priority,
              (t.decision->>'amount')::int AS amount, t.decision->>'action' AS action
              FROM tickets t JOIN users u ON u.user_id=t.customer_id
              {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY t.created_at DESC, t.ticket_id DESC LIMIT 100"""
    return rows(db, sql, **params)


@router.get("/tickets/{tid}")
def get_ticket(tid: str, user=Depends(current_user), db: Session = Depends(get_db)):
    """Load a ticket and related activity while hiding private analysis from customers."""
    t = one(db, "SELECT * FROM tickets WHERE ticket_id=:t", t=tid)
    if not t or (user["role"] == "CUSTOMER" and t["customer_id"] != user["user_id"]):
        raise HTTPException(404, "Ticket not found")   # 404, not 403: don't reveal it exists
    t["messages"] = rows(db, """SELECT m.id, m.sender, m.body, m.created_at,
                                       COALESCE((SELECT array_agg(a.id ORDER BY a.id) FROM attachments a WHERE a.message_id = m.id),
                                                '{}') AS photos
                                FROM messages m WHERE m.ticket_id=:t ORDER BY m.id""", t=tid)
    t["actions"] = rows(db, "SELECT * FROM proposed_actions WHERE ticket_id=:t ORDER BY id", t=tid)
    t["photos"] = rows(db, """SELECT id, filename, content_type, size_bytes, created_at FROM attachments
                              WHERE ticket_id=:t ORDER BY id""", t=tid)       # evidence for the reviewer (no image bytes)
    t["details"] = _order_details(db, t["order_id"], t["customer_id"]) if t["order_id"] else None
    if user["role"] != "CUSTOMER":
        t["agent_cap_inr"] = load_params().agent_approval_cap_inr
    if user["role"] == "CUSTOMER":   # internal analysis stays with staff
        t.pop("analysis", None)
        if t.get("decision"):
            t["decision"] = {k: t["decision"].get(k) for k in ("outcome", "action", "amount", "refund_method")}
    return t


def _order_details(db: Session, order_id: str, customer_id: str) -> dict | None:
    """What the customer may see about the ticket's order: items, payment, delivery and where the parcel is."""
    o = load_order(db, order_id)
    if not o or o.customer_id != customer_id:      # never show another customer's order
        return None
    return {"items": ", ".join(i.name + (f" ×{i.qty}" if i.qty > 1 else "") for i in o.items), "paid_inr": o.paid,
            "payment_mode": o.payment_mode, "order_status": o.status, "promised_by": o.promised_by,
            "delivered_at": o.delivered_at, "tracking": tracking_text(o, settings.app_now)}


def _pending_action(db: Session, tid: str) -> dict:
    """Find the newest action awaiting a staff decision for the specified ticket."""
    a = one(db, "SELECT * FROM proposed_actions WHERE ticket_id=:t AND status IN ('PROPOSED','QUEUED') ORDER BY id DESC LIMIT 1", t=tid)
    return a


class FollowUpIn(BaseModel):
    """A customer's reply in their ticket's thread."""

    message: str = Field(default="", max_length=1000)
    photo: PhotoIn | None = None


@router.get("/attachments/{aid}")
def get_attachment(aid: int, user=Depends(current_user), db: Session = Depends(get_db)):
    """A ticket photo, for the customer who owns the ticket or for staff. Served as an image, never as a page."""
    a = one(db, """SELECT a.data, a.content_type, t.customer_id FROM attachments a
                   JOIN tickets t ON t.ticket_id = a.ticket_id WHERE a.id=:i""", i=aid)
    if not a or (user["role"] == "CUSTOMER" and a["customer_id"] != user["user_id"]):
        raise HTTPException(404, "Photo not found")
    return Response(content=bytes(a["data"]), media_type=a["content_type"],
                    headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff",
                             "Content-Disposition": "inline", "Content-Security-Policy": "default-src 'none'"})


@router.post("/tickets/{tid}/messages")
def ticket_follow_up(tid: str, body: FollowUpIn, user=Depends(require_role("CUSTOMER")), db: Session = Depends(get_db)):
    """Continue the conversation on a ticket; returns the updated ticket."""
    if not body.message.strip() and body.photo is None:
        raise HTTPException(400, "Write a message or attach a photo.")
    try:
        pipeline.follow_up(db, user, tid, body.message.strip(), _photo(body.photo))
    except LookupError:
        raise HTTPException(404, "Ticket not found")
    except attachments.BadPhoto as e:
        db.rollback()
        raise HTTPException(400, str(e))
    return get_ticket(tid, user, db)


@router.post("/tickets/{tid}/approve")
def approve(tid: str, user=Depends(require_role(*STAFF)), db: Session = Depends(get_db)):
    """Approve a pending ticket, enforce agent limits, execute its action, and audit the result."""
    t = one(db, "SELECT * FROM tickets WHERE ticket_id=:t FOR UPDATE", t=tid)
    if not t or t["status"] != "PENDING_APPROVAL":
        raise HTTPException(409, "Ticket is not waiting for approval")
    a = _pending_action(db, tid)
    amount = a["amount_inr"] if a else 0
    cap = load_params().agent_approval_cap_inr
    if user["role"] == "AGENT" and amount > cap:
        raise HTTPException(403, f"Above the agent limit of ₹{cap:,}: needs an admin")
    actor = f"{user['role'].lower()}:{user['first_name']}"
    result = {"executed": False, "why": "nothing to execute (denial confirmed)"}
    if a:
        result = execute(db, a["id"], actor)
    msg = (f"Update on {tid}: your request has been approved by our team." +
           (f" Refund {result['refund_id']} for ₹{amount:,} is being processed." if result.get("refund_id") else "") +
           (" Your replacement and free pickup are booked." if a and a["action_type"] == "REPLACEMENT" else ""))
    if not a and t["decision"] and str(t["decision"].get("action", "")).startswith("DENY"):
        msg = f"Update on {tid}: after review, we've confirmed this request isn't eligible under our policy. We're sorry."
    db.execute(text("""UPDATE tickets SET status='RESOLVED', assigned_to=:u, updated_at=:now,
                       execution = CASE WHEN :ex THEN 'APPROVED_AND_EXECUTED' ELSE 'APPROVED' END WHERE ticket_id=:t"""),
               {"u": user["user_id"], "now": settings.app_now, "t": tid, "ex": bool(result.get("executed"))})
    db.execute(text("INSERT INTO messages (ticket_id, sender, body, created_at) VALUES (:t,'AGENT',:b,:now)"),
               {"t": tid, "b": msg, "now": settings.app_now})
    record(db, actor, tid, "AGENT_APPROVED", {"result": result})
    db.commit()
    return {"ok": True, "result": result}


@router.post("/tickets/{tid}/reject")
def reject(tid: str, body: RejectIn, user=Depends(require_role(*STAFF)), db: Session = Depends(get_db)):
    """Reject a pending action, escalate its ticket, and record the reason in the audit log."""
    t = one(db, "SELECT * FROM tickets WHERE ticket_id=:t FOR UPDATE", t=tid)
    if not t or t["status"] != "PENDING_APPROVAL":
        raise HTTPException(409, "Ticket is not waiting for approval")
    actor = f"{user['role'].lower()}:{user['first_name']}"
    db.execute(text("UPDATE proposed_actions SET status='REJECTED', decided_by=:u, decided_at=now() WHERE ticket_id=:t AND status IN ('PROPOSED','QUEUED')"),
               {"u": actor, "t": tid})
    db.execute(text("UPDATE tickets SET status='ESCALATED', assigned_to=:u, updated_at=:now WHERE ticket_id=:t"),
               {"u": user["user_id"], "now": settings.app_now, "t": tid})
    record(db, actor, tid, "AGENT_REJECTED", {"reason": body.reason})
    db.commit()
    return {"ok": True}


@router.get("/eval/scenarios")
def eval_scenarios(user=Depends(require_role(*STAFF)), db: Session = Depends(get_db)):
    """Return the staff-only decision-scenario replay and per-check results."""
    return evaluation.scenarios(db)


@router.get("/eval/classifier")
def eval_classifier(user=Depends(require_role(*STAFF)), db: Session = Depends(get_db)):
    """Keyword-baseline scores (instant), plus the last saved LLM run and any run in progress."""
    llm = evaluation.last_llm_run(db)
    res = evaluation.classifier(limit=(llm or {}).get("limit"))   # same messages as the last LLM run: like for like
    return {"baseline": {k: res[k] for k in ("validation", "test")},
            "llm": llm, "llm_run": dict(evaluation.LLM_RUN), "llm_config": llm_describe()}


class EvalRunIn(BaseModel):
    """How many labelled messages per split to score with the LLM (None = all 247)."""

    limit: int | None = Field(default=30, ge=5, le=300)


@router.post("/eval/classifier/llm/stop")
def eval_classifier_llm_stop(user=Depends(require_role(*STAFF))):
    """Stop the running LLM evaluation after its current call; the previous result is kept."""
    return {"stopping": evaluation.stop_llm_run()}


@router.post("/eval/classifier/llm")
def eval_classifier_llm(body: EvalRunIn, user=Depends(require_role(*STAFF))):
    """Start scoring the configured LLM in the background; poll GET /eval/classifier for progress."""
    if not llm_describe()["configured"]:
        raise HTTPException(409, f"LLM not usable: {llm_describe()['status']}")
    if not evaluation.start_llm_run(body.limit):
        raise HTTPException(409, "An LLM evaluation is already running")
    return {"started": True}


@router.get("/audit")
def audit(ticket_id: str | None = None, user=Depends(require_role(*STAFF)), db: Session = Depends(get_db)):
    """Return recent audit events, optionally filtered to one ticket."""
    q = "SELECT id, ts, actor, ticket_id, event, payload, left(hash, 12) AS hash FROM audit_log"
    if ticket_id:
        return rows(db, q + " WHERE ticket_id=:t ORDER BY id", t=ticket_id)
    return rows(db, q + " ORDER BY id DESC LIMIT 40")


@router.get("/audit/verify")
def audit_verify(user=Depends(require_role(*STAFF)), db: Session = Depends(get_db)):
    """Verify every hash-chain link and return the integrity result to staff."""
    return verify_chain(db)


# ---- LLM settings (admin) ------------------------------------------------------------------

@router.get("/admin/llm")
def get_llm_config(user=Depends(require_role("ADMIN")), db: Session = Depends(get_db)):
    """Current LLM settings (key shown only as its last 4 characters) and the demo cache size."""
    return llm_describe() | {"cache_entries": llm_cache.count(db), "cache_enabled": settings.llm_cache,
                             "reply_enabled": settings.llm_reply_enabled}


@router.post("/admin/llm/cache/clear")
def clear_llm_cache(user=Depends(require_role("ADMIN")), db: Session = Depends(get_db)):
    """Forget every cached LLM answer, so the next calls go to the model again."""
    n = llm_cache.clear(db)
    record(db, f"admin:{user['user_id']}", None, "LLM_CACHE_CLEARED", {"entries": n})
    db.commit()
    return {"cleared": n}


# ---- demo controls (admin) ------------------------------------------------------------------

@router.post("/admin/demo/reset")
def demo_reset(user=Depends(require_role("ADMIN")), db: Session = Depends(get_db)):
    """Back to the seeded store: all tickets, refunds created in the demo, and audit entries are cleared."""
    from app.services import demo_reset as reset_service
    if prewarm.status()["running"] or evaluation.LLM_RUN["running"]:
        raise HTTPException(409, "Wait for the running pre-warm or evaluation to finish first")
    # The login check above read `users` in this request's transaction. End it now, or the reset's
    # TRUNCATE (on its own connection) would wait for this request forever.
    db.rollback()
    db.close()
    try:
        return reset_service.reset(f"admin:{user['user_id']}")
    except reset_service.Busy as e:
        raise HTTPException(409, str(e))


@router.post("/admin/demo/prewarm")
def demo_prewarm(user=Depends(require_role("ADMIN"))):
    """Run the scripted demo complaints through the LLM once, in the background, to fill the cache."""
    if not llm_describe()["configured"]:
        raise HTTPException(409, f"LLM not usable: {llm_describe()['status']}")
    if not prewarm.start_background():
        raise HTTPException(409, "A pre-warm is already running")
    return prewarm.status()


@router.get("/admin/demo/prewarm")
def demo_prewarm_status(user=Depends(require_role("ADMIN"))):
    return prewarm.status()


@router.put("/admin/llm")
def put_llm_config(body: LLMConfigIn, user=Depends(require_role("ADMIN")), db: Session = Depends(get_db)):
    """Switch provider/model at runtime. Saved (without the key) so it survives a restart."""
    try:
        saved = llm_factory.update(body.provider, body.model, body.base_url, body.api_key, body.clear_key)
    except ValueError as e:
        raise HTTPException(422, str(e))
    llm_factory.save(db, saved, user["user_id"])
    record(db, f"admin:{user['user_id']}", None, "LLM_SETTINGS_CHANGED",
           saved | {"key_changed": bool(body.api_key), "key_cleared": body.clear_key})
    db.commit()
    return llm_describe()


@router.delete("/admin/llm")
def reset_llm_config(user=Depends(require_role("ADMIN")), db: Session = Depends(get_db)):
    """Forget Settings overrides and any key typed there; go back to the .env defaults."""
    llm_factory.reset()
    llm_factory.delete_saved(db)
    record(db, f"admin:{user['user_id']}", None, "LLM_SETTINGS_RESET", {})
    db.commit()
    return llm_describe()


class ModelListIn(BaseModel):
    """The provider and URL currently in the Settings form (may be unsaved), and an optional key typed there."""

    provider: str = Field(max_length=40)
    base_url: str = Field(default="", max_length=300)
    api_key: str | None = Field(default=None, max_length=500)


@router.post("/admin/llm/models")
def llm_models(body: ModelListIn, user=Depends(require_role("ADMIN"))):
    """Which models the provider offers to this key, for the Settings model picker. The key is never returned."""
    from app.ai.llm import LLMError
    try:
        return {"models": llm_factory.list_models(body.provider, body.base_url, body.api_key)}
    except LLMError as e:
        raise HTTPException(502, str(e))


@router.post("/admin/llm/test")
def test_llm_config(user=Depends(require_role("ADMIN"))):
    """Send one short, made-up complaint to the current model and report what came back."""
    import time

    from app.ai import extract_llm
    from app.ai.llm import LLMError, get_llm

    client = get_llm()
    if client is None:
        return {"ok": False, "error": llm_describe()["status"]}
    client = getattr(client, "inner", client)       # always a real call here, never the demo cache
    sample = "My kettle stopped heating after two days. I want a refund."
    t0 = time.perf_counter()
    res = None
    try:
        res = client.complete_json(extract_llm.SYSTEM_PROMPT, extract_llm.user_prompt(sample, ["Electric Kettle 1.5L"]),
                                   extract_llm.SCHEMA, name="complaint_labels")
        out = extract_llm.parse(res.text)
    except LLMError as e:
        return {"ok": False, "error": str(e), "latency_ms": int((time.perf_counter() - t0) * 1000)}
    except Exception as e:
        raw = (res.text if res else "").strip()
        hint = " (empty reply: a reasoning model may have used up its tokens thinking; try a non-reasoning model)" if not raw else ""
        return {"ok": False, "latency_ms": int((time.perf_counter() - t0) * 1000),
                "error": f"model replied, but not in the expected format ({type(e).__name__}){hint}",
                "raw_reply": raw[:400], "json_mode": res.json_mode if res else None}
    return {"ok": True, "model": res.model, "latency_ms": res.latency_ms, "json_mode": res.json_mode,
            "sample": sample, "labels": {"intent": out.intent, "category": out.category, "sentiment": out.sentiment}}
