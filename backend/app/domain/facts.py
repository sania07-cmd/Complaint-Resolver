"""Plain dataclasses the rules work on, and the one function that builds them from the DB.

Rules never touch the database: they receive these facts and return a result.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.db import one, rows

LIVE_REFUND = ("PROPOSED", "APPROVED", "PROCESSING", "COMPLETED")


@dataclass(frozen=True)
class Item:
    order_item_id: str
    name: str
    category: str
    unit_price: int
    qty: int
    line_total: int
    warranty_months: int
    returnable: bool


@dataclass(frozen=True)
class Payment:
    method: str
    amount: int
    status: str
    at: datetime


@dataclass(frozen=True)
class Refund:
    amount: int
    status: str
    order_item_id: str | None
    created_at: datetime


@dataclass(frozen=True)
class Shipment:
    status: str
    promised_by: date
    last_scan_at: datetime | None
    last_scan_location: str | None


@dataclass(frozen=True)
class OrderFacts:
    order_id: str
    customer_id: str
    status: str
    payment_mode: str
    total: int
    shipping_fee: int
    promised_by: date
    delivered_at: datetime | None
    items: tuple[Item, ...]
    payments: tuple[Payment, ...]
    shipment: Shipment | None
    refunds: tuple[Refund, ...]
    has_voucher: bool = False

    @property
    def captured(self) -> list[Payment]:
        return [p for p in self.payments if p.status == "CAPTURED"]

    @property
    def paid(self) -> int:
        return sum(p.amount for p in self.captured)


@dataclass(frozen=True)
class CustomerFacts:
    customer_id: str
    refunds_in_window: int          # refunds in the last repeat_claim_window_days
    prior_tickets_on_order: int = 0


@dataclass
class Extraction:
    """What the LLM (or, in this demo, the keyword baseline) understood."""
    intent: str
    category: str
    sentiment: str = "NEUTRAL"
    priority: str = "MEDIUM"
    risk_flags: list[str] = field(default_factory=list)
    injection: bool = False
    target_item: str | None = None
    partial_qty: int | None = None   # "one of the two mugs" -> 1
    confidence_case: str = "NORMAL"  # NORMAL | ORDER_NOT_IDENTIFIABLE | NO_POLICY_MATCH | INJECTION | NOT_OWNER
    fault: str | None = None         # injected system fault (R22 tests)
    source: str = "baseline"


def load_order(db: Session, order_id: str) -> OrderFacts | None:
    o = one(db, "SELECT * FROM orders WHERE order_id=:o", o=order_id)
    if not o:
        return None
    items = rows(db, """SELECT oi.*, p.warranty_months, p.returnable_change_of_mind
                        FROM order_items oi JOIN products p USING (product_id)
                        WHERE order_id=:o ORDER BY order_item_id""", o=order_id)
    pays = rows(db, "SELECT * FROM payments WHERE order_id=:o ORDER BY payment_sequential", o=order_id)
    sh = one(db, "SELECT * FROM shipments WHERE order_id=:o", o=order_id)
    refs = rows(db, "SELECT * FROM refunds WHERE order_id=:o", o=order_id)
    v = one(db, "SELECT 1 AS x FROM vouchers WHERE order_id=:o", o=order_id)
    return OrderFacts(
        order_id=o["order_id"], customer_id=o["customer_id"], status=o["status"],
        payment_mode=o["payment_mode"], total=o["total_amount_inr"], shipping_fee=o["shipping_fee_inr"],
        promised_by=o["promised_by"], delivered_at=o["delivered_at"],
        items=tuple(Item(i["order_item_id"], i["name"], i["category"], i["unit_price_inr"], i["qty"],
                         i["line_total_inr"], i["warranty_months"], i["returnable_change_of_mind"]) for i in items),
        payments=tuple(Payment(p["method"], p["amount_inr"], p["status"], p["captured_at"] or p["created_at"])
                       for p in pays),
        shipment=Shipment(sh["status"], sh["promised_by"], sh["last_scan_at"], sh["last_scan_location"]) if sh else None,
        refunds=tuple(Refund(r["amount_inr"], r["status"], r["order_item_id"], r["created_at"]) for r in refs),
        has_voucher=bool(v),
    )


def load_customer(db: Session, customer_id: str, order_id: str | None, now: datetime, window_days: int) -> CustomerFacts:
    since = now - timedelta(days=window_days)
    n = one(db, """SELECT count(*) AS n FROM refunds r JOIN orders o USING (order_id)
                   WHERE o.customer_id=:c AND r.created_at >= :since
                   AND r.status IN ('PROPOSED','APPROVED','PROCESSING','COMPLETED')""", c=customer_id, since=since)["n"]
    pt = 0
    if order_id:
        pt = one(db, "SELECT count(*) AS n FROM prior_tickets WHERE order_id=:o", o=order_id)["n"]
    return CustomerFacts(customer_id, n, pt)
