"""Eligibility rules R1–R12, R15, R16. Pure functions: facts in, RuleResult out.

No database, no LLM, no clock: `now` is passed in.
"""
from dataclasses import dataclass, field
from datetime import datetime

from app.domain.facts import LIVE_REFUND, Extraction, Item, OrderFacts
from app.domain.params import Params

ELIGIBLE, INELIGIBLE, INFO, NEEDS_HUMAN = "ELIGIBLE", "INELIGIBLE", "INFO", "NEEDS_HUMAN"


@dataclass
class RuleResult:
    """Result of evaluating eligibility rules, including action details and explanations."""

    rule: str | None
    status: str                    # ELIGIBLE | INELIGIBLE | INFO | NEEDS_HUMAN
    action: str = "NONE"           # REFUND, REPLACEMENT, DENY, DENY+WARRANTY_GUIDANCE, VOUCHER, ...
    amount: int = 0
    refund_method: str | None = None
    item: Item | None = None
    needs_photo: bool = False
    reasons: list[str] = field(default_factory=list)
    also: list[str] = field(default_factory=list)


def refund_method(order: OrderFacts) -> str:
    """Apply R15 to choose the supported refund destination for an order."""
    methods = {p.method for p in order.captured}
    if order.payment_mode == "COD" or methods == {"COD"}:
        return "BANK_TRANSFER|STORE_CREDIT"
    if methods == {"GIFT_CARD"}:
        return "GIFT_CARD"
    return "ORIGINAL_METHOD"


def _pick_item(order: OrderFacts, ex: Extraction) -> Item | None:
    """Resolve the extracted item name, or infer an item only for single-item orders."""
    if ex.target_item:
        t = ex.target_item.lower()
        for it in order.items:
            if it.name.lower() == t or t in it.name.lower() or it.name.lower() in t:
                return it
    return order.items[0] if len(order.items) == 1 else None


def _item_amount(order: OrderFacts, item: Item, ex: Extraction) -> tuple[int, list[str]]:
    """R12 + R16: refund the item (or part of it), never more than was paid."""
    notes = []
    if len(order.items) == 1 and not (ex.partial_qty and ex.partial_qty < item.qty):
        amount = order.total                       # whole order incl. shipping
    else:
        qty = min(ex.partial_qty or item.qty, item.qty)
        amount = item.unit_price * qty
        notes.append(f"R16 partial: {qty} × ₹{item.unit_price}")
    if amount > order.paid:
        notes.append(f"R12 capped at amount paid ₹{order.paid}")
        amount = order.paid
    return amount, notes


def _live_refund(order: OrderFacts, item: Item | None) -> bool:
    """Check for an active refund at order level or for the selected item."""
    for r in order.refunds:
        if r.status in LIVE_REFUND and (r.order_item_id is None or item is None or r.order_item_id == item.order_item_id):
            return True
    return False


def evaluate(ex: Extraction, order: OrderFacts, p: Params, now: datetime) -> RuleResult:
    """Evaluate the category-specific policy rules without performing database I/O."""
    cat = ex.category
    item = _pick_item(order, ex)

    # R11: one refund per order/item. A repeat request becomes a status update.
    if cat in {"PRODUCT_DEFECTIVE", "PRODUCT_DAMAGED", "RETURNS", "PAYMENT", "WRONG_ITEM"} and _live_refund(order, item):
        return RuleResult("R11", INFO, "STATUS_UPDATE", reasons=["REFUND_ALREADY_EXISTS"])

    if cat == "PRODUCT_DEFECTIVE":
        if order.status != "DELIVERED" or not order.delivered_at or not item:
            return RuleResult(None, NEEDS_HUMAN, reasons=["NOT_DELIVERED_OR_ITEM_UNCLEAR"])
        days = (now.date() - order.delivered_at.date()).days
        if days <= p.defective_window_days:
            if ex.intent == "REPLACEMENT_REQUEST":
                return RuleResult("R1", ELIGIBLE, "REPLACEMENT", item=item, reasons=[f"day {days} ≤ {p.defective_window_days}"])
            amt, notes = _item_amount(order, item, ex)
            return RuleResult("R1", ELIGIBLE, "REFUND", amt, refund_method(order), item,
                              reasons=[f"defect reported on day {days} ≤ {p.defective_window_days}", *notes])
        action = "DENY+WARRANTY_GUIDANCE" if item.warranty_months > 0 else "DENY"
        return RuleResult("R5", INELIGIBLE, action, item=item, also=["R1"],
                          reasons=[f"day {days} > {p.defective_window_days}", f"warranty {item.warranty_months} months"])

    if cat == "PRODUCT_DAMAGED":
        if not order.delivered_at or not item:
            return RuleResult(None, NEEDS_HUMAN, reasons=["NOT_DELIVERED_OR_ITEM_UNCLEAR"])
        hours = (now - order.delivered_at).total_seconds() / 3600
        if hours > p.damage_report_window_hours:
            return RuleResult("R2", NEEDS_HUMAN, reasons=[f"reported {hours:.0f} h after delivery > {p.damage_report_window_hours} h"])
        amt, notes = _item_amount(order, item, ex)
        also = ["R6"] if item.category in p.non_returnable_categories or not item.returnable else []
        return RuleResult("R2", ELIGIBLE, "REFUND", amt, refund_method(order), item,
                          needs_photo=amt > p.damage_photo_required_above_inr, also=also,
                          reasons=[f"reported {hours:.0f} h after delivery ≤ {p.damage_report_window_hours} h", *notes])

    if cat == "WRONG_ITEM":
        if not order.delivered_at:
            return RuleResult(None, NEEDS_HUMAN, reasons=["NOT_DELIVERED"])
        days = (now.date() - order.delivered_at.date()).days
        if days > p.wrong_item_window_days:
            return RuleResult("R3", INELIGIBLE, "DENY", item=item, reasons=[f"day {days} > {p.wrong_item_window_days}"])
        if ex.intent == "REFUND_REQUEST" and item:
            amt, notes = _item_amount(order, item, ex)
            return RuleResult("R3", ELIGIBLE, "REFUND", amt, refund_method(order), item, reasons=[f"day {days}", *notes])
        return RuleResult("R3", ELIGIBLE, "REPLACEMENT", item=item, reasons=[f"day {days} ≤ {p.wrong_item_window_days}", "free pickup"])

    if cat == "RETURNS":
        if not order.delivered_at or not item:
            return RuleResult(None, NEEDS_HUMAN, reasons=["NOT_DELIVERED_OR_ITEM_UNCLEAR"])
        if item.category in p.non_returnable_categories or not item.returnable:
            return RuleResult("R6", INELIGIBLE, "DENY", item=item, reasons=[f"{item.category} is not returnable for change of mind"])
        days = (now.date() - order.delivered_at.date()).days
        if days > p.return_window_days:
            return RuleResult("R4", INELIGIBLE, "DENY", item=item, reasons=[f"day {days} > {p.return_window_days}"])
        amt = item.line_total - p.return_shipping_fee_inr
        return RuleResult("R4", ELIGIBLE, "REFUND", amt, refund_method(order), item,
                          reasons=[f"day {days} ≤ {p.return_window_days}", f"₹{item.line_total} − ₹{p.return_shipping_fee_inr} return fee"])

    if cat == "PAYMENT":
        cap = order.captured
        failed = [x for x in order.payments if x.status == "FAILED"]
        if len(cap) >= 2:
            by_amount: dict[int, list] = {}
            for x in cap:
                by_amount.setdefault(x.amount, []).append(x)
            dup = [v for v in by_amount.values() if len(v) >= 2]
            if dup:
                a, b = sorted(dup[0], key=lambda x: x.at)[:2]
                gap = (b.at - a.at).total_seconds() / 60
                if gap <= p.duplicate_charge_window_minutes:
                    return RuleResult("R7", ELIGIBLE, "REFUND", b.amount, refund_method(order),
                                      reasons=[f"two captures of ₹{b.amount} {gap:.0f} min apart"])
                return RuleResult("R7", NEEDS_HUMAN, reasons=[f"equal payments {gap/60:.1f} h apart > {p.duplicate_charge_window_minutes} min"])
            if sum(x.amount for x in cap) == order.total:
                return RuleResult("R7", INFO, "INFO", reasons=["split payment that sums to the order total"])
        if len(cap) == 1 and failed:
            return RuleResult("R7", INFO, "INFO", reasons=["first attempt failed; only one capture"])
        return RuleResult("R7", NEEDS_HUMAN, reasons=["only one payment in our records; bank check needed"])

    if cat == "DELIVERY" and order.status == "DELIVERED" and order.delivered_at:
        # Already delivered: lateness is fixed by the delivery date, not today's date.
        late = (order.delivered_at.date() - order.promised_by).days
        when = f"{order.delivered_at:%d %b}"
        if late >= p.delay_voucher_threshold_days and not order.has_voucher:
            return RuleResult("R9", ELIGIBLE, "VOUCHER", p.delay_voucher_amount_inr,
                              reasons=[f"delivered on {when}, {late} days after the promised date (≥ {p.delay_voucher_threshold_days})"])
        status = f"{late} days after the promised date" if late > 0 else "on or before the promised date"
        return RuleResult("R9", INFO, "INFO", reasons=[f"our records show it was delivered on {when}, {status}"
                                                       + ("; a delay voucher was already issued" if late >= p.delay_voucher_threshold_days else "")
                                                       + ". If you didn't receive it, reply on this ticket and we'll investigate with the courier"])

    if cat == "DELIVERY":
        sh = order.shipment
        if not sh:
            return RuleResult(None, NEEDS_HUMAN, reasons=["NO_SHIPMENT"])
        late = (now.date() - sh.promised_by).days
        scan_age = (now - sh.last_scan_at).days if sh.last_scan_at else 999
        if late >= p.lost_package_threshold_days and scan_age >= p.lost_package_threshold_days:
            return RuleResult("R9", ELIGIBLE, "REFUND+VOUCHER", order.paid, refund_method(order), also=["R15"],
                              reasons=[f"{late} days late, no scan for {scan_age} days → lost"])
        if late >= p.delay_voucher_threshold_days and not order.has_voucher:
            return RuleResult("R9", ELIGIBLE, "VOUCHER", p.delay_voucher_amount_inr,
                              reasons=[f"{late} days late (≥ {p.delay_voucher_threshold_days})", f"last scan {sh.last_scan_location}"])
        return RuleResult("R9", INFO, "INFO", reasons=[f"{max(late, 0)} days late; status {sh.status}"])

    if cat == "CANCELLATION":
        if order.status in p.cancellable_statuses:
            amt = order.paid
            return RuleResult("R8", ELIGIBLE, "CANCEL", amt, refund_method(order) if amt else None,
                              reasons=[f"status {order.status}: free cancellation", "nothing to refund (COD)" if not amt else f"refund ₹{amt}"])
        return RuleResult("R8", INELIGIBLE, "DENY", reasons=[f"status {order.status}: already shipped, offer return after delivery"])

    return RuleResult(None, NEEDS_HUMAN, reasons=["NO_RULE_FOR_CATEGORY"])
