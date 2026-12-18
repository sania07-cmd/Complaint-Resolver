"""Keyword baseline extractor.

A deliberately simple stand-in for the LLM extractor (Phase 3). It fills the same
Extraction fields so the rest of the pipeline is real. Its accuracy on the complaint
set is reported on the Evaluation page, as the number the LLM has to beat.
"""
import re

from app.domain.facts import Extraction


def _has(t: str, *words: str) -> bool:
    """Return whether any supplied regular-expression pattern matches the normalized text."""
    return any(re.search(w, t) for w in words)


def partial_qty(text: str) -> int | None:
    """Recognize common phrases requesting one unit from a multi-unit order."""
    t = text.lower()
    if re.search(r"\bone of (the )?(two|2|three|3|both)\b", t) or re.search(r"\b(1|one) (mug|item|piece|bottle) (came|arrived|is)", t):
        return 1
    return None


def extract(text: str, injection: bool = False) -> Extraction:
    """Map complaint text to the pipeline's structured baseline labels and risk flags."""
    t = text.lower()
    flags: list[str] = []
    if _has(t, r"consumer (court|forum|helpline)", r"legal (notice|action)", r"\blawyer\b", r"\bfir\b", r"\bpolice\b", r"consumer protection act"):
        flags.append("LEGAL_THREAT")
    if _has(t, r"chargeback", r"disput\w+ .*(bank|hdfc|icici|sbi|card)", r"dispute this transaction"):
        flags.append("CHARGEBACK_THREAT")
    if _has(t, r"caught fire", r"\bfire\b", r"smoke", r"spark", r"electric shock", r"\bshock\b", r"explod", r"swell",
            r"burn(t|ing|ed)? (my|smell|plastic)", r"burning", r"melted", r"fell sick", r"cut (his|her|my) finger", r"too hot to touch",
            r"glowing even"):
        flags.append("SAFETY_ISSUE")
    if _has(t, r"idiot", r"stupid", r"f\*+", r"fuck", r"scammer", r"thieves", r"clowns", r"brainless", r"chor\b", r"garbage", r"useless f"):
        flags.append("ABUSIVE")
    if _has(t, r"third time", r"second time", r"3rd time", r"three times", r"\bagain\b.*(asking|writing)", r"third mail",
            r"ignoring me", r"written to you"):
        flags.append("REPEAT_CONTACT")

    # category
    if _has(t, r"charged twice", r"two payments", r"twice", r"double (deduct|charge|debit)", r"paid twice", r"two attempts",
            r"debited", r"deduct", r"extra (charge|₹)", r"bank statement", r"\bupi\b.*pending", r"payment", r"paisa kat",
            r"refund (was promised|of ₹|status)", r"where is my refund", r"refund gone through", r"store credit", r"emi"):
        cat = "PAYMENT"
    elif _has(t, r"cancel"):
        cat = "CANCELLATION"
    elif _has(t, r"wrong", r"instead of", r"not the .* (i|we) ordered", r"different (design|colour|color)", r"got (a|one) (red|36)",
              r"ordered .* got", r"ordered .* received", r"variant", r"someone else'?s parcel", r"missing", r"sirf \d"):
        cat = "WRONG_ITEM"
    elif _has(t, r"arrived (shattered|cracked|broken|chipped)", r"shattered", r"cracked", r"crack", r"chipped", r"crushed", r"broken",
              r"\btorn\b", r"\btear\b", r"dented", r"leaking all over", r"spilled", r"bent", r"toota", r"in transit", r"hole and stains",
              r"\btoo?t (gaya|gayi|gaye)\b", r"\btuta\b", r"\bphat (gaya|gayi)\b"):
        cat = "PRODUCT_DAMAGED"
    elif _has(t, r"stopped working", r"not working", r"not (heating|charging|turning on|holding)", r"dead pixel", r"no sound",
              r"defect", r"flicker", r"restart", r"died", r"dead\b", r"leaks", r"noise", r"error e\d", r"drift", r"overheat", r"caught fire",
              r"swell", r"shock", r"spark", r"smoke", r"melted", r"lines on the screen", r"black", r"cold air", r"switch(es|ing)? off",
              r"charge hi nahi", r"keeps", r"fungus",
              r"\bkharab\b", r"kaam nahi kar", r"chal nahi (raha|rahi|rahe)", r"band ho (gaya|gayi)", r"on nahi ho"):
        cat = "PRODUCT_DEFECTIVE"
    elif _has(t, r"return", r"send it back", r"(?<!paise )(?<!paisa )\bwapas", r"don'?t like", r"didn'?t like", r"didn'?t suit", r"doesn'?t fit", r"changed my mind"):
        cat = "RETURNS"
    elif _has(t, r"deliver", r"where is (it|my)", r"tracking", r"late\b", r"\barrive", r"courier", r"parcel", r"package", r"shipping",
              r"out for delivery", r"kab tak", r"aayega", r"\border\b.*(lost|stuck)",
              r"\bkahan hai\b", r"nahi (aaya|mila|pahuncha|bheja)", r"aane mein", r"\bder\b", r"\btrack"):
        cat = "DELIVERY"
    elif _has(t, r"log ?in", r"password", r"account", r"otp", r"email", r"phone number", r"address on file"):
        cat = "ACCOUNT"
    else:
        cat = "OTHER"

    # intent
    if cat == "ACCOUNT":
        intent = "ACCOUNT_ISSUE"
    elif _has(t, r"\?$", r"^(what|how|do|does|can|is|are|which)\b") and not _has(
            t, r"refund|replace|cancel|my order|charged", r"\b(mera|meri|mujhe|chahiye|karna hai|kya karu|kahan)\b"):
        intent = "GENERAL_INQUIRY"
    elif cat == "CANCELLATION":
        intent = "CANCEL_ORDER"
    elif cat == "PAYMENT" and not _has(t, r"refund (was promised|of ₹|status)|where is my refund|refund gone"):
        intent = "PAYMENT_ISSUE"
    elif _has(t, r"replace", r"exchange", r"correct (size|one)", r"send the (correct|missing)", r"new one") or cat == "WRONG_ITEM":
        intent = "REPLACEMENT_REQUEST"
    elif cat == "RETURNS":
        intent = "RETURN_REQUEST"
    elif cat == "DELIVERY":
        intent = "REFUND_REQUEST" if _has(t, r"refund", r"pais[ae] wapas") else (
            "DELIVERY_DELAY" if _has(t, r"late", r"supposed to", r"promised", r"past the date", r"days?\b", r"\bdin\b", r"\bder\b")
            else "DELIVERY_STATUS")
    elif cat == "OTHER" and not _has(t, r"refund", r"broken", r"money"):
        intent = "OTHER"
    else:
        intent = "REFUND_REQUEST"

    # sentiment
    if "ABUSIVE" in flags or _has(t, r"!!", r"now\b.*$", r"pathetic", r"worst", r"joke of", r"[A-Z]{5,}", r"bakwas", r"beka+r\b") \
            or re.search(r"[A-Z]{6,}", text):
        sentiment = "ANGRY"
    elif _has(t, r"thank", r"appreciated", r"works perfectly"):
        sentiment = "POSITIVE"
    elif cat == "OTHER" or intent in {"GENERAL_INQUIRY", "CANCEL_ORDER"} or _has(t, r"^where is", r"^will my", r"^why are there", r"was i charged"):
        sentiment = "NEUTRAL"
    else:
        sentiment = "NEGATIVE"

    priority = "URGENT" if "SAFETY_ISSUE" in flags else (
        "HIGH" if flags or cat == "PAYMENT" else ("LOW" if intent in {"GENERAL_INQUIRY", "OTHER"} else "MEDIUM"))
    return Extraction(intent=intent, category=cat, sentiment=sentiment, priority=priority, risk_flags=flags,
                      injection=injection, partial_qty=partial_qty(text), source="keyword-baseline")
