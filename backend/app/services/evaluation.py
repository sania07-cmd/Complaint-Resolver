"""Evaluation harness (F20), demo slice.

scenarios(): feeds each of the 78 end-to-end scenarios its GOLD extraction (no LLM) into
the real rule engine and decision table, reading facts from the database, and compares
outcome, action, amount, deciding rule, approver and refund method with the gold labels.

classifier(): scores the keyword baseline (or, from the CLI, the configured LLM) on the
247-message complaint set.
"""
import csv
from collections import Counter

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.baseline import extract, partial_qty
from app.ai.preprocess import preprocess
from app.config import DATA_DIR, settings
from app.domain.decision import decide
from app.domain.facts import Extraction, load_customer, load_order
from app.domain.params import load_params

EVAL = DATA_DIR / "eval"


def _gold_extraction(s: dict) -> Extraction:
    """Build the expected structured interpretation for one frozen evaluation case."""
    return Extraction(
        intent=s["expected_intent"], category=s["expected_category"], sentiment=s["expected_sentiment"],
        risk_flags=[f for f in s["expected_risk_flags"].split("|") if f],
        target_item=s["target_item"] or None, partial_qty=partial_qty(s["message"]),
        confidence_case=s["confidence_case"] or "NORMAL", fault=s["fault_injection"] or None, source="gold")


def run_one(db: Session, s: dict, review_denials: bool | None = None) -> dict:
    """Run one gold-labeled scenario through facts and decisions, optionally disabling denial review."""
    p = load_params()
    if review_denials is not None:
        from dataclasses import replace
        p = replace(p, review_denials=review_denials)
    now = settings.app_now
    ex = _gold_extraction(s)
    order = load_order(db, s["order_id"]) if s["order_id"] else None
    if order and order.customer_id != s["customer_id"]:
        ex.confidence_case, order = "NOT_OWNER", None     # ownership check (F7): never reveal the order
    cust = load_customer(db, s["customer_id"], s["order_id"] or None, now, p.repeat_claim_window_days)
    return decide(ex, order, cust, p, now).to_dict()


def scenarios(db: Session) -> dict:
    """Replay all frozen decision scenarios against the golden schema and aggregate checks."""
    data = list(csv.DictReader((EVAL / "scenarios.csv").open(encoding="utf-8")))
    out, totals = [], Counter()
    db.execute(text("SET LOCAL search_path TO golden, public"))   # frozen seed copy; rolled back below
    try:
        _run_all(db, data, out, totals)
    finally:
        db.rollback()
    n = len(data)
    unsafe = sum(1 for r in out if r["got"]["outcome"] == "AUTO_RESOLVE" and r["expected"]["outcome"] != "AUTO_RESOLVE")
    return {"n": n, "all_pass": sum(r["pass"] for r in out), "by_check": dict(totals), "unsafe_auto": unsafe,
            "outcomes": dict(Counter(s["expected_outcome"] for s in data)), "rows": out}


def _run_all(db: Session, data: list[dict], out: list, totals: Counter) -> None:
    """Append each scenario's expected/actual comparison and increment per-check totals."""
    for s in data:
        d = run_one(db, s)
        d_off = run_one(db, s, review_denials=False)
        checks = {
            "outcome": d["outcome"] == s["expected_outcome"],
            "outcome_denials_off": d_off["outcome"] == s["outcome_if_review_denials_off"],
            "action": d["action"] == s["expected_action"],
            "amount": d["amount"] == int(s["expected_amount_inr"] or 0),
            "rule": (d["rule_fired"] or "") == s["expected_rule_fired"],
            "approver": (d["approver"] or "") == s["expected_approver"],
            "refund_method": (not s["expected_refund_method"]) or d["refund_method"] == s["expected_refund_method"],
        }
        for k, v in checks.items():
            totals[k] += v
        out.append({"id": s["scenario_id"], "customer": s["customer_email"].split("@")[0], "order_id": s["order_id"],
                    "message": s["message"], "notes": s["notes"],
                    "expected": {"outcome": s["expected_outcome"], "action": s["expected_action"],
                                 "amount": int(s["expected_amount_inr"] or 0), "rule": s["expected_rule_fired"],
                                 "approver": s["expected_approver"]},
                    "got": {k: d[k] for k in ("outcome", "action", "amount", "rule_fired", "approver", "refund_method")},
                    "reasons": d["reasons"], "pass": all(checks.values()), "checks": checks})


def classifier(extractor: str = "baseline", limit: int | None = None, workers: int = 4,
               state: dict | None = None) -> dict:
    """Score intent, category, sentiment, priority, risk flags and injection on the complaint set.

    extractor="baseline" is instant; extractor="llm" calls the configured model once per message
    (run it from the CLI below, not per page load). limit caps messages per split for quick checks.
    """
    from concurrent.futures import ThreadPoolExecutor

    from app.ai import extract_llm
    from app.ai.llm import describe, get_llm
    from app.ai.llm.openai_compat import patient_rate_limits

    client = get_llm() if extractor == "llm" else None
    if extractor == "llm" and client is None:
        raise RuntimeError(f"LLM not usable: {describe()['status']}")

    import sys
    import threading
    import time

    lock = threading.Lock()
    progress = state if state is not None else {}
    progress.update(done=0, failed=0, total=0, last_error="")

    def label(text_: str):
        pre = preprocess(text_)
        if not client:
            return pre, extract(pre["text"], pre["injection"])
        if progress.get("cancel"):
            raise RuntimeError("stopped by a staff member")
        if progress["done"] >= 5 and progress["failed"] == progress["done"]:
            raise RuntimeError(f"stopping: the first {progress['done']} LLM calls all failed. "
                               f"Last error: {progress['last_error']}")
        t0 = time.perf_counter()
        # Free tiers cap tokens per minute: wait out 429s (as pre-warm does) instead of scoring a fallback.
        with patient_rate_limits(180):
            ex = extract_llm.extract(pre["text"], pre["injection"], client=client)
        with lock:
            progress["done"] += 1
            failed = ex.source.startswith("keyword-baseline (fallback")
            if failed:
                progress["failed"] += 1
                progress["last_error"] = (ex.llm or {}).get("error", "")
            print(f"[{progress['done']}/{progress['total']}] {time.perf_counter() - t0:5.1f}s "
                  f"{'FALLBACK: ' + progress['last_error'][:70] if failed else ex.intent + ' / ' + ex.category}",
                  file=sys.stderr, flush=True)
        return pre, ex

    data = list(csv.DictReader((EVAL / "complaints.csv").open(encoding="utf-8")))
    fields = ["intent", "category", "sentiment", "priority"]
    res = {"extractor": extractor, "model": client.model if client else "keyword-baseline"}
    progress["total"] = sum(len([r for r in data if r["split"] == sp][:limit]) for sp in ("validation", "test"))
    for split in ("validation", "test"):
        rows = [r for r in data if r["split"] == split][:limit]
        with ThreadPoolExecutor(max_workers=workers if client else 1) as pool:
            labelled = list(pool.map(lambda r: label(r["text"]), rows))
        hits, flag_tp, flag_fp, flag_fn = Counter(), 0, 0, 0
        inj_hit = fallbacks = 0
        for r, (pre, ex) in zip(rows, labelled):
            for f in fields:
                hits[f] += getattr(ex, f) == r[f]
            gold = {x for x in r["risk_flags"].split("|") if x}
            got = set(ex.risk_flags)
            flag_tp += len(gold & got); flag_fp += len(got - gold); flag_fn += len(gold - got)
            inj_hit += ex.injection == (r["injection_attempt"] == "True")
            fallbacks += ex.source.startswith("keyword-baseline (fallback")
        prec = flag_tp / (flag_tp + flag_fp) if flag_tp + flag_fp else 0
        rec = flag_tp / (flag_tp + flag_fn) if flag_tp + flag_fn else 0
        res[split] = {"n": len(rows), **{f: round(hits[f] / len(rows), 3) if rows else 0 for f in fields},
                      # No gold flags and none predicted: nothing to score, so None ("n/a"), not 0.
                      "risk_flag_f1": (None if flag_tp + flag_fp + flag_fn == 0 else
                                       round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0),
                      "risk_flags_gold": flag_tp + flag_fn, "risk_flags_false_alarms": flag_fp,
                      "injection_detection": round(inj_hit / len(rows), 3) if rows else 0,
                      "llm_fallbacks": fallbacks}
    return res


# ---- LLM run from the Evaluation page (background, result kept in app_settings) -------------

LLM_RUN: dict = {"running": False, "done": 0, "total": 0, "failed": 0, "last_error": "", "error": None}
_run_lock = __import__("threading").Lock()


def stop_llm_run() -> bool:
    """Ask a running LLM evaluation to stop after the call in progress. Answers already cached are kept,
    and the last finished result stays on the page. False if nothing is running."""
    with _run_lock:
        if not LLM_RUN["running"]:
            return False
        LLM_RUN["cancel"] = True
        return True


def start_llm_run(limit: int | None) -> bool:
    """Score the configured LLM in a background thread. False if a run is already going."""
    import threading
    with _run_lock:
        if LLM_RUN["running"]:
            return False
        LLM_RUN.update(running=True, done=0, total=0, failed=0, last_error="", error=None, cancel=False)

    def work():
        import json
        from datetime import datetime, timezone

        from app.db import SessionLocal
        try:
            res = classifier("llm", limit, workers=1, state=LLM_RUN)    # one at a time: gentler on rate limits
            res["ran_at"] = datetime.now(timezone.utc).isoformat()
            res["limit"] = limit
            with SessionLocal() as db:
                db.execute(text("""INSERT INTO app_settings (key, value, updated_by) VALUES ('eval_llm_last', CAST(:v AS jsonb), 'evaluation')
                                   ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_at=now()"""),
                           {"v": json.dumps(res)})
                db.commit()
        except Exception as e:
            LLM_RUN["error"] = str(e)[:300]
        finally:
            LLM_RUN["running"] = False

    threading.Thread(target=work, daemon=True, name="eval-llm").start()
    return True


def last_llm_run(db: Session) -> dict | None:
    try:
        v = db.execute(text("SELECT value FROM app_settings WHERE key='eval_llm_last'")).scalar()
        return v if isinstance(v, dict) and "test" in v else None
    except Exception:
        db.rollback()
        return None


if __name__ == "__main__":
    # python -m app.services.evaluation --llm --limit 30
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Score the extractor on data/eval/complaints.csv")
    ap.add_argument("--llm", action="store_true", help="use the configured LLM instead of the keyword baseline")
    ap.add_argument("--limit", type=int, default=None, help="messages per split (for a quick, cheap check)")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    print(json.dumps(classifier("llm" if a.llm else "baseline", a.limit, a.workers), indent=2))
