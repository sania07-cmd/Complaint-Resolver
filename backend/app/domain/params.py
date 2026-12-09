"""Policy parameters: the single source of truth for every number the rules use.

Read from policy_kb/policy_params.json, which build_params.py generates from the
same policy documents the replies cite. Policy text and code cannot drift apart.
"""
import json
from dataclasses import dataclass
from functools import lru_cache

from app.config import DATA_DIR


@dataclass(frozen=True)
class Params:
    """Typed policy thresholds consumed by eligibility and decision rules."""

    defective_window_days: int
    damage_report_window_hours: int
    damage_photo_required_above_inr: int
    wrong_item_window_days: int
    return_window_days: int
    return_shipping_fee_inr: int
    non_returnable_categories: tuple[str, ...]
    duplicate_charge_window_minutes: int
    delay_voucher_threshold_days: int
    delay_voucher_amount_inr: int
    lost_package_threshold_days: int
    cancellable_statuses: tuple[str, ...]
    auto_refund_cap_inr: int
    agent_approval_cap_inr: int
    repeat_claim_max_refunds: int
    repeat_claim_window_days: int
    escalate_risk_flags: tuple[str, ...]
    high_value_threshold_inr: int
    review_denials: bool


@lru_cache
def load_params() -> Params:
    """Load active policy parameters once, converting JSON lists to immutable tuples."""
    raw = json.loads((DATA_DIR / "policy_kb" / "policy_params.json").read_text())["active_params"]
    fields = Params.__dataclass_fields__
    kw = {}
    for k in fields:
        v = raw[k]
        kw[k] = tuple(v) if isinstance(v, list) else v
    return Params(**kw)
