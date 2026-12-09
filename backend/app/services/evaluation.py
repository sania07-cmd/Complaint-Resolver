"""Evaluation harness (F20), demo slice.

scenarios(): feeds each of the 78 end-to-end scenarios its GOLD extraction (no LLM) into
the real rule engine and decision table, reading facts from the database, and compares
outcome, action, amount, deciding rule, approver and refund method with the gold labels.

classifier(): runs the keyword baseline over the 247-message complaint set.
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


def classifier() -> dict:
    """Score baseline intent, category, sentiment, priority, risk, and injection labels."""
    data = list(csv.DictReader((EVAL / "complaints.csv").open(encoding="utf-8")))
    fields = ["intent", "category", "sentiment", "priority"]
    res = {}
    for split in ("validation", "test"):
        rows = [r for r in data if r["split"] == split]
        hits, flag_tp, flag_fp, flag_fn = Counter(), 0, 0, 0
        inj_hit = 0
        for r in rows:
            pre = preprocess(r["text"])
            ex = extract(pre["text"], pre["injection"])
            for f in fields:
                hits[f] += getattr(ex, f) == r[f]
            gold = {x for x in r["risk_flags"].split("|") if x}
            got = set(ex.risk_flags)
            flag_tp += len(gold & got); flag_fp += len(got - gold); flag_fn += len(gold - got)
            inj_hit += pre["injection"] == (r["injection_attempt"] == "True")
        prec = flag_tp / (flag_tp + flag_fp) if flag_tp + flag_fp else 0
        rec = flag_tp / (flag_tp + flag_fn) if flag_tp + flag_fn else 0
        res[split] = {"n": len(rows), **{f: round(hits[f] / len(rows), 3) for f in fields},
                      "risk_flag_f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0,
                      "injection_detection": round(inj_hit / len(rows), 3)}
    return res
