"""Reply drafting, demo slice: templates filled by code from the decision facts.

Phase 5 replaces the templates with an LLM draft that must use the same
{{PLACEHOLDERS}}, followed by the safety check. Numbers always come from code.
"""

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


def _rs(n: int) -> str:
    """Format an integer amount in rupees using Indian-style digit grouping."""
    return f"₹{n:,}"


def draft(name: str, d: dict, execution: str, citations: list[dict], ticket_id: str) -> str:
    """Render a customer response from decided facts, execution state, and optional policy citation."""
    cite = f" [{citations[0]['id']}]" if citations else ""
    hi = f"Hi {name},"
    o, a = d["outcome"], d["action"]
    if o == "ESCALATE":
        return (f"{hi} thanks for writing in. A support specialist is reviewing your request and will reply within "
                f"our response time{cite}. Your ticket number is {ticket_id}.")
    if o == "PENDING_APPROVAL":
        return (f"{hi} thanks for the details. A specialist is reviewing your request before we confirm the next step{cite}. "
                f"We'll update ticket {ticket_id} soon.")
    if a == "STATUS_UPDATE":
        return f"{hi} a refund already exists for this order, so we haven't created another one{cite}. It is being processed; ticket {ticket_id}."
    if a == "INFO":
        why = "; ".join(d.get("reasons") or [])
        return f"{hi} here's what we found: {why}{cite}. Ticket {ticket_id}."
    if a.startswith("DENY"):
        extra = " Your product has a manufacturer warranty; we've included the claim steps." if "WARRANTY" in a else ""
        return f"{hi} we're sorry, but this request isn't eligible under our policy{cite}.{extra} Ticket {ticket_id}."
    what = ACTION_TEXT.get(a, a.lower()).format(amount=_rs(d["amount"]))
    if execution == "QUEUED":
        return (f"{hi} your request qualifies for {what} under our policy{cite}. A team member confirms every payout; "
                f"you'll get an update on ticket {ticket_id} within 24 hours.")
    method = (f" Your refund of {_rs(d['amount'])} will go {METHOD_TEXT[d['refund_method']]}."
              if d.get("refund_method") in METHOD_TEXT and d["amount"] and a in {"CANCEL", "REFUND", "REFUND+VOUCHER"} else "")
    return f"{hi} we're sorry about this. We've arranged {what}{cite}.{method} Ticket {ticket_id}."
