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


def classifier(extractor: str = "baseline", limit: int | None = None, workers: int = 4) -> dict:
    """Score intent, category, sentiment, priority, risk flags and injection on the complaint set.

    extractor="baseline" is instant; extractor="llm" calls the configured model once per message
    (run it from the CLI below, not per page load). limit caps messages per split for quick checks.
    """
    from concurrent.futures import ThreadPoolExecutor

    from app.ai import extract_llm
    from app.ai.llm import describe, get_llm

    client = get_llm() if extractor == "llm" else None
    if extractor == "llm" and client is None:
        raise RuntimeError(f"LLM not usable: {describe()['status']}")

    def label(text_: str):
        pre = preprocess(text_)
        ex = extract_llm.extract(pre["text"], pre["injection"], client=client) if client else extract(pre["text"], pre["injection"])
        return pre, ex

    data = list(csv.DictReader((EVAL / "complaints.csv").open(encoding="utf-8")))
    fields = ["intent", "category", "sentiment", "priority"]
    res = {"extractor": extractor, "model": client.model if client else "keyword-baseline"}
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
                      "risk_flag_f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0,
                      "injection_detection": round(inj_hit / len(rows), 3) if rows else 0,
                      "llm_fallbacks": fallbacks}
    return res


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
