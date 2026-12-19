"""Execution policy: deciding is not the same as paying.

After the decision table says AUTO_RESOLVE, this chooses whether the action runs now.
Non-cash fixes run at once; cash refunds go to a one-click approval queue unless the
admin allows small automatic refunds (AUTO) or chooses SHADOW mode.
"""
NON_CASH = {"REQUEST_PHOTO", "REPLACEMENT", "VOUCHER", "CANCEL", "INFO", "STATUS_UPDATE", "DENY", "DENY+WARRANTY_GUIDANCE", "NONE"}


def execution_mode(outcome: str, action: str, amount: int, mode: str, cap: int) -> str:
    """Choose whether an approved outcome executes, queues, or is only shadow-recorded."""
    if outcome != "AUTO_RESOLVE":
        return "NONE"            # a person decides first
    if action in NON_CASH:
        return "EXECUTE"
    if mode == "AUTO" and amount <= cap:
        return "EXECUTE"
    return "SHADOW" if mode == "SHADOW" else "QUEUED"
    