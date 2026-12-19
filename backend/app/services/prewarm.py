"""Demo pre-warm: run the scripted demo complaints through the LLM once, so the cache holds the answers.

During the demo the same complaint then comes back in milliseconds, with the same labels and wording
as in rehearsal. It runs the pipeline's own analyze() and reply_for(), which write nothing, so the
prompts match the real pipeline exactly and no tickets are created.

Which complaints: each demo customer's pre-filled message (the one the login buttons put in the
complaint box), for the scenario's order and for the order the form pre-selects (the newest one).
Run it after "Reset demo data": a customer's earlier tickets and refunds change the decision, and
so the reply prompt.

    python -m app.services.prewarm
"""
import csv
import threading
import time

from app.config import DATA_DIR

STATE: dict = {"running": False, "done": 0, "total": 0, "llm_calls_cached": 0, "errors": [], "finished_at": None}
_lock = threading.Lock()


def demo_cases(db) -> list[tuple[str, str, str]]:
    """(customer_id, message, order_id) for each demo customer's pre-filled complaint."""
    from app.db import rows
    seen, cases = set(), []
    for r in csv.DictReader((DATA_DIR / "store" / "demo_accounts.csv").open(encoding="utf-8")):
        if r["customer_id"] in seen or not r.get("sample_message"):
            continue
        seen.add(r["customer_id"])
        newest = rows(db, "SELECT order_id FROM orders WHERE customer_id=:c ORDER BY placed_at DESC LIMIT 1",
                      c=r["customer_id"])
        orders = {o for o in [r["orders"].split("|")[0].strip(), newest[0]["order_id"] if newest else ""] if o}
        cases += [(r["customer_id"], r["sample_message"], o) for o in sorted(orders)]
    return cases


def prewarm(db) -> dict:
    """Run every demo case once. Returns the final STATE."""
    from app.services.pipeline import analyze, reply_for
    cases = demo_cases(db)
    with _lock:
        STATE.update(running=True, done=0, total=len(cases), llm_calls_cached=0, errors=[], finished_at=None)
    from app.ai.llm.openai_compat import patient_rate_limits
    try:
        with patient_rate_limits(300):
            for cid, msg, order_id in cases:
                try:
                    a = analyze(db, cid, msg, order_id)
                    _, meta = reply_for(db, cid, a, "T-PREWARM")
                    cached = int(bool((a.ex.llm or {}).get("cached"))) + int(bool(meta.get("cached")))
                    reason = meta.get("reason") or ""
                    errs = [x for x in [(a.ex.llm or {}).get("error"),
                                        reason if reason.startswith(("LLM error", "draft rejected", "no LLM")) else None] if x]
                except Exception as e:                     # one bad case must not stop the rest
                    db.rollback()
                    cached, errs = 0, [f"{type(e).__name__}: {e}"]
                with _lock:
                    STATE["done"] += 1
                    STATE["llm_calls_cached"] += cached
                    STATE["errors"] += [f"{cid} {order_id}: {x}"[:200] for x in errs]
    finally:
        db.rollback()                                  # analyze() writes nothing; this just ends the transaction
        with _lock:
            STATE.update(running=False, finished_at=time.strftime("%H:%M:%S"))
    return dict(STATE)


def start_background() -> bool:
    """Start a pre-warm in a background thread. False if one is already running."""
    with _lock:
        if STATE["running"]:
            return False
        STATE["running"] = True

    def work():
        from app.db import SessionLocal
        with SessionLocal() as db:
            prewarm(db)

    threading.Thread(target=work, daemon=True, name="prewarm").start()
    return True


def status() -> dict:
    with _lock:
        return dict(STATE) | {"errors": STATE["errors"][-10:], "error_count": len(STATE["errors"])}


if __name__ == "__main__":
    import json

    from app.db import SessionLocal
    with SessionLocal() as session:
        print(json.dumps(prewarm(session), indent=2))
