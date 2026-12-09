"""Policy retrieval, demo slice: Postgres full-text search with a category pre-filter
and the policy version in force on the order date.

Phase 4 adds MiniLM embeddings in policy_chunks.embedding (pgvector), fuses both
rankings with RRF, and reranks with a cross-encoder.
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.db import rows

SLUGS = {
    "PRODUCT_DEFECTIVE": ["defective-items-policy", "warranty-policy", "refund-policy"],
    "PRODUCT_DAMAGED": ["damaged-in-transit-policy", "refund-policy"],
    "WRONG_ITEM": ["wrong-item-policy", "refund-policy"],
    "RETURNS": ["returns-policy", "refund-policy"],
    "DELIVERY": ["delivery-policy", "refund-policy"],
    "PAYMENT": ["payments-policy", "refund-policy"],
    "CANCELLATION": ["cancellation-policy", "refund-policy"],
    "ACCOUNT": ["account-and-privacy-policy"],
    "OTHER": ["grievance-and-escalation-policy"],
}
RULE_HINTS = {
    "R1": "defective time window 10 days refund replacement", "R2": "damaged transit 48 hours photo",
    "R3": "wrong item window replacement pickup", "R4": "return window change of mind fee",
    "R5": "after window warranty claim manufacturer", "R6": "non-returnable categories",
    "R7": "duplicate charge payments", "R8": "cancel shipped cancellation charges",
    "R9": "late delivery compensation voucher lost package", "R10": "marked delivered not received",
    "R11": "one refund per order tracking", "R13": "refund", "R14": "refund", "R17": "refund",
    "R18": "specialist handles case", "R19": "specialist handles case", "R22": "specialist handles case",
    "R21": "specialist handles case",
}


def retrieve(db: Session, message: str, category: str, rule: str | None, at: datetime, k: int = 3) -> list[dict]:
    """Fetch top category- and effective-date-matched policy sections for a complaint."""
    query = f"{message} {RULE_HINTS.get(rule or '', '')}"
    slugs = SLUGS.get(category, SLUGS["OTHER"]) + ["grievance-and-escalation-policy"]
    hits = rows(db, """
        WITH q AS (SELECT to_tsquery('english', replace(plainto_tsquery('english', :q)::text, '&', '|')) AS tq)
        SELECT slug, title, version, section, body, ts_rank_cd(tsv, q.tq) AS score
        FROM policy_chunks, q
        WHERE slug = ANY(:slugs)
          AND (effective_from IS NULL OR effective_from <= :at)
          AND (effective_to IS NULL OR :at < effective_to)
          AND section NOT ILIKE '%Examples%' AND section NOT ILIKE '%Regulatory%'
        ORDER BY score DESC LIMIT :k""", q=query, slugs=slugs, at=at.date(), k=k)
    return [{"id": f"P{i+1}", "slug": h["slug"], "title": h["title"], "version": h["version"],
             "section": h["section"], "text": h["body"][:600], "score": round(float(h["score"]), 3)}
            for i, h in enumerate(hits)]
