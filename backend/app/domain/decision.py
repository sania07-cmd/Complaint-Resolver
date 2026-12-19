"""Decision table (F9): ordered gates, first match wins -> AUTO_RESOLVE | PENDING_APPROVAL | ESCALATE.

Every gate is recorded in `trace`, so the agent dashboard can show exactly why.
"""
from dataclasses import asdict, dataclass, field
from datetime import datetime

from app.domain.facts import CustomerFacts, Extraction, OrderFacts
from app.domain.params import Params
from app.domain.rules import ELIGIBLE, INELIGIBLE, INFO, NEEDS_HUMAN, RuleResult, evaluate

AUTO, PENDING, ESCALATE = "AUTO_RESOLVE", "PENDING_APPROVAL", "ESCALATE"
NEEDS_INFO = "NEEDS_INFO"          # waiting for the customer (a photo of the damage)
PHOTO_RECEIVED = "photo of the damage received"
CASH_ACTIONS = {"REFUND", "REFUND+VOUCHER"}


@dataclass
class Decision:
    """Outcome plus its chosen action and ordered trace of evaluated gates."""

    outcome: str
    rule_fired: str | None
    action: str = "NONE"
    amount: int = 0
    refund_method: str | None = None
    approver: str | None = None
    rule_result: str | None = None
    item: str | None = None
    reasons: list[str] = field(default_factory=list)
    trace: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Serialize this decision, including nested trace and reason fields."""
        return asdict(self)


def _approver(amount: int, p: Params) -> str:
    """Select the minimum approver role permitted for a proposed refund amount."""
    return "ADMIN" if amount > p.agent_approval_cap_inr else "AGENT"


def decide(ex: Extraction, order: OrderFacts | None, cust: CustomerFacts | None, p: Params, now: datetime,
           has_photo: bool = False) -> Decision:
    """Apply ordered safety and eligibility gates, returning at the first deciding condition.

    has_photo: the ticket has a photo attached (a fact from the database, never from the message text)."""
    trace: list[dict] = []

    def gate(name: str, rule: str, fired: bool, note: str = "") -> bool:
        """Append one gate result to the user-visible trace and return its fired state."""
        trace.append({"gate": name, "rule": rule, "fired": fired, "note": note})
        return fired

    def esc(rule: str | None, reasons: list[str], rr: RuleResult | None = None) -> Decision:
        """Build a human-escalation result while retaining the gates evaluated so far."""
        return Decision(ESCALATE, rule, rule_result=NEEDS_HUMAN, reasons=reasons, trace=trace)

    # 1 · R22 system error
    if gate("System error (AI down, tool error, bad output twice, over 6 tool calls)", "R22", bool(ex.fault), ex.fault or ""):
        return esc("R22", [f"fault: {ex.fault}"])
    # 2 · R18 risk flags
    flags = [f for f in ex.risk_flags if f in p.escalate_risk_flags]
    if gate("Risk flag: legal, chargeback, safety, abusive", "R18", bool(flags), ", ".join(flags)):
        return esc("R18", [f"risk flags: {', '.join(flags)}"])
    # 3 · F9-3 not automatable intents
    if gate("Intent is OTHER or ACCOUNT_ISSUE", "F9-3", ex.intent in {"OTHER", "ACCOUNT_ISSUE"}, ex.intent):
        return esc("F9-3", [f"intent {ex.intent} is handled by people"])
    # 4 · R19 low confidence
    low = ex.confidence_case != "NORMAL" or ex.injection
    if order is None and ex.intent != "GENERAL_INQUIRY":
        low, ex.confidence_case = True, ex.confidence_case if ex.confidence_case != "NORMAL" else "ORDER_NOT_IDENTIFIABLE"
    if gate("Low confidence: no order, weak policy match, injection, not owner", "R19", low, ex.confidence_case):
        return esc("R19", [f"confidence case: {ex.confidence_case}" + (" + injection pattern" if ex.injection else "")])

    if order is None:  # general question, answered from policy
        gate("General question answered from policy", "—", True)
        return Decision(AUTO, None, "INFO", rule_result=INFO, reasons=["policy answer"], trace=trace)

    # 5 · R10 marked delivered but not received. Only when the customer says it never arrived (or asks where
    # it is); "it came late" on a delivered order is a delay question, answered by R9 from the delivery date.
    r10 = (ex.category == "DELIVERY" and order.status == "DELIVERED"
           and (ex.says_not_received or ex.intent != "DELIVERY_DELAY"))
    if gate("Marked delivered, customer says not received", "R10", r10):
        return esc("R10", ["courier investigation needed"])

    rr = evaluate(ex, order, p, now)
    base = dict(action=rr.action, amount=rr.amount, refund_method=rr.refund_method, rule_result=rr.status,
                item=rr.item.name if rr.item else None, reasons=rr.reasons)
    trace.append({"gate": f"Rules evaluated → {rr.status}", "rule": rr.rule or "—", "fired": False, "note": "; ".join(rr.reasons)})

    if rr.status == NEEDS_HUMAN:
        gate("Rules need a human check", rr.rule or "—", True)
        return Decision(ESCALATE, rr.rule, rule_result=NEEDS_HUMAN, reasons=rr.reasons, trace=trace)

    # 5b · R2 evidence: a damage claim needs a photo before anything else is decided
    photo_rule = ("Damage claim needs a photo" if p.damage_photo_required_above_inr <= 0
                  else f"Damage claim above ₹{p.damage_photo_required_above_inr:,} needs a photo")
    if gate(f"{photo_rule}: none attached yet", "R2", rr.needs_photo and not has_photo, "ask the customer for one"):
        return Decision(NEEDS_INFO, "R2", action="REQUEST_PHOTO", rule_result=rr.status, item=base["item"],
                        reasons=[*rr.reasons, "waiting for a photo of the damage"], trace=trace)
    if rr.needs_photo:
        base["reasons"] = [*rr.reasons, PHOTO_RECEIVED]

    cash = rr.status == ELIGIBLE and rr.action in CASH_ACTIONS
    # 6 · R17 repeat claims
    if gate(f"More than {p.repeat_claim_max_refunds} refunds in {p.repeat_claim_window_days} days", "R17",
            cash and cust is not None and cust.refunds_in_window > p.repeat_claim_max_refunds,
            f"{cust.refunds_in_window if cust else 0} refunds"):
        return Decision(PENDING, "R17", approver=_approver(rr.amount, p), trace=trace, **base)
    # 7 · R13 / R14 money limits
    if gate(f"Refund above ₹{p.auto_refund_cap_inr:,}", "R13·R14", cash and rr.amount > p.auto_refund_cap_inr, f"₹{rr.amount:,}"):
        rule = "R14" if rr.amount > p.agent_approval_cap_inr else "R13"
        return Decision(PENDING, rule, approver=_approver(rr.amount, p), trace=trace, **base)
    # 8 · R20 angry + (repeat contact or high value)
    repeat = "REPEAT_CONTACT" in ex.risk_flags or (cust is not None and cust.prior_tickets_on_order >= 2)
    angry = ex.sentiment == "ANGRY" and (repeat or rr.amount > p.high_value_threshold_inr)
    if gate("Angry and (repeat contact or high value)", "R20", angry and rr.status == ELIGIBLE):
        return Decision(PENDING, "R20", approver=_approver(rr.amount, p), trace=trace, **base)
    # 9 · R2 photo needed
    if gate(f"{photo_rule}: photo received, a person checks it", "R2", rr.needs_photo):
        return Decision(PENDING, "R2", approver=_approver(rr.amount, p), trace=trace, **base)
    # 10 · eligible or info
    if gate("Rules say eligible, or question answered", rr.rule or "—", rr.status in {ELIGIBLE, INFO}):
        return Decision(AUTO, rr.rule, trace=trace, **base)
    # 11 · ineligible
    if rr.status == INELIGIBLE:
        if gate("Rules say ineligible (review_denials on)", "R21", p.review_denials):
            return Decision(PENDING, "R21", approver="AGENT", trace=trace, **{**base, "amount": 0})
        return Decision(AUTO, rr.rule, trace=trace, **{**base, "amount": 0})
    gate("Rules can't decide", "—", True)
    return Decision(ESCALATE, None, trace=trace, reasons=rr.reasons)
