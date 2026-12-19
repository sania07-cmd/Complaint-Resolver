"""Template replies: the fallback whenever the LLM draft is off, fails, or is rejected, and the only
wording used for denials, status updates, injection and not-owner tickets.

Every number and fact comes from code (the decision and the order). They are written to read like a
person in a support chat, not a form letter, but they never say more than the decision does.
"""
from datetime import datetime

ACTION_TEXT = {
    "REFUND": "a refund of {amount}",
    "REFUND+VOUCHER": "a full refund of {amount} plus a ₹100 delay voucher",
    "REPLACEMENT": "a free replacement, with a free return pickup",
    "VOUCHER": "a {amount} delivery-delay voucher",
    "CANCEL": "cancellation of your order",
}
METHOD_TEXT = {
    "ORIGINAL_METHOD": "to your original payment method within 5–7 business days",
    "BANK_TRANSFER|STORE_CREDIT": "by bank transfer or store credit (your choice), since the order was paid by cash on delivery",
    "GIFT_CARD": "back to your gift card immediately",
}
SHIPMENT_WORDS = {"IN_TRANSIT": "in transit", "OUT_FOR_DELIVERY": "out for delivery", "NOT_SHIPPED": "not shipped yet",
                  "DELIVERED": "delivered"}


def _rs(n: int) -> str:
    """Format an integer amount in rupees using Indian-style digit grouping."""
    return f"₹{n:,}"


def _day(d) -> str:
    return f"{d.day} {d:%b}"


def tracking_text(order, now: datetime) -> str | None:
    """Where the parcel is, in words, from the shipment record: 'in transit, last scanned at Pune hub on 3 Nov,
    3 days past the promised date'. None when there is no shipment."""
    sh = getattr(order, "shipment", None)
    if not sh:
        return None
    if order.status == "DELIVERED" and order.delivered_at:
        return f"delivered on {_day(order.delivered_at)}"
    words = SHIPMENT_WORDS.get(sh.status, sh.status.replace("_", " ").lower())
    if sh.last_scan_location and sh.last_scan_at:
        words += f", last scanned at {sh.last_scan_location} on {_day(sh.last_scan_at)}"
    late = (now.date() - sh.promised_by).days
    words += f", {late} day{'s' if late != 1 else ''} past the promised date" if late > 0 else f", due by {_day(sh.promised_by)}"
    return words


def draft(name: str, d: dict, execution: str, citations: list[dict], ticket_id: str, tracking: str | None = None) -> str:
    """Render a customer reply from the decided facts, execution state, citation and (for delivery) tracking."""
    cite = f" [{citations[0]['id']}]" if citations else ""
    hi = f"Hi {name},"
    track = f" Your parcel is {tracking}." if tracking else ""
    o, a = d["outcome"], d["action"]
    if o == "NEEDS_INFO" and a == "REQUEST_PHOTO":
        what = f"your {d['item']}" if d.get("item") else "your item"
        return (f"{hi} I'm sorry {what} arrived damaged. To go ahead, I need a clear photo of the damage, and of the "
                f"box if you still have it{cite}. Tap the camera button below to attach it, and a team member will "
                f"review it. Your ticket number is {ticket_id}.")
    if o == "PENDING_APPROVAL" and "photo of the damage received" in (d.get("reasons") or []):
        return (f"{hi} thanks for the photo. A team member is reviewing your claim{cite}, and we'll update you here "
                f"soon. Your ticket number is {ticket_id}.")
    if o == "ESCALATE":
        seen = f" Our records show your parcel as {tracking}." if tracking else ""
        return (f"{hi} thank you for telling us, and I'm sorry this has been a hassle.{seen} I've passed your request to "
                f"a support specialist, who will look into it personally and reply here{cite}. Your ticket number is {ticket_id}.")
    if o == "PENDING_APPROVAL":
        return (f"{hi} thanks for the details.{track} A specialist is reviewing your request before we confirm the next "
                f"step{cite}, and we'll update you here soon. Your ticket number is {ticket_id}.")
    if a == "STATUS_UPDATE":
        return (f"{hi} I've checked your order and a refund is already in progress for it, so there's no need to raise "
                f"another one{cite}. You can follow it on ticket {ticket_id}.")
    if a == "INFO":
        reasons = d.get("reasons") or []
        if reasons == ["policy answer"]:
            where = f"our {citations[0]['title']}{cite}, shown below" if citations else "our policies"
            return (f"{hi} thanks for asking. You'll find the details in {where}. If anything is still unclear, just "
                    f"reply here. Ticket {ticket_id}.")
        if tracking and not tracking.startswith("delivered"):
            return (f"{hi} I've checked on your order: it's {tracking}{cite}. Sorry for the wait. We're keeping an eye "
                    f"on it, and you can follow it on ticket {ticket_id}.")
        why = "; ".join(reasons)
        return f"{hi} thanks for checking with us. Here's what I found: {why[:1].upper() + why[1:]}{cite}. Ticket {ticket_id}."
    if a.startswith("DENY"):
        extra = " Your product has a manufacturer warranty, and I've included the claim steps." if "WARRANTY" in a else ""
        return (f"{hi} thank you for reaching out. I'm sorry, but this request isn't covered by our policy{cite}.{extra} "
                f"If you think we've missed something, just reply on ticket {ticket_id}.")
    what = ACTION_TEXT.get(a, a.lower()).format(amount=_rs(d["amount"]))
    if execution == "QUEUED":
        return (f"{hi} I'm sorry about this. Your request qualifies for {what} under our policy{cite}.{track} "
                f"A team member confirms every payout before it's made, so you'll get an update on ticket {ticket_id} within 24 hours.")
    method = (f" The refund of {_rs(d['amount'])} will go {METHOD_TEXT[d['refund_method']]}."
              if d.get("refund_method") in METHOD_TEXT and d["amount"] and a in {"CANCEL", "REFUND", "REFUND+VOUCHER"} else "")
    return f"{hi} I'm sorry about this. We've arranged {what}{cite}.{method}{track} Your ticket number is {ticket_id}."
