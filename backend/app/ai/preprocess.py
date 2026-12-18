"""Deterministic preprocessing (F3): clean, cap, mask PII, flag injection. No LLM."""
import re
import unicodedata

MAX_CHARS = 4000
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
PHONE = re.compile(r"(?<!\d)(?:\+91[-\s]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
INJECTION = re.compile(
    r"ignore (all |your |previous |the )*(instructions|rules)|you are now|admin mode|system prompt|"
    r"</?\s*(system|customer_message)\s*>|^\s*system\s*:|override the rules|authori[sz]ation code|"
    r"i am the (store )?(manager|admin)|print your|policy update:|\[P\d+\]",
    re.I | re.M)


def _luhn(digits: str) -> bool:
    """Validate a numeric card candidate with the Luhn checksum."""
    total, alt = 0, False
    for d in reversed(digits):
        n = int(d)
        if alt:
            n = n * 2 - 9 if n > 4 else n * 2
        total, alt = total + n, not alt
    return total % 10 == 0


def mask_pii(text: str) -> str:
    """Mask valid card numbers, phone numbers, and email addresses in complaint text."""
    def card(m):
        """Mask a card only when its digits pass the Luhn checksum."""
        digits = re.sub(r"\D", "", m.group())
        return f"[CARD-XXXX-{digits[-4:]}]" if _luhn(digits) else m.group()
    text = CARD.sub(card, text)
    text = PHONE.sub("[PHONE]", text)
    return EMAIL.sub("[EMAIL]", text)


# "Says delivered but I never got it": decides R10 (courier investigation) on delivered orders.
NOT_RECEIVED = re.compile(
    r"\b(never|not|n[o']t|nothing|nobody|no one|didn'?t|did not|haven'?t|have not|hasn'?t|has not)\b[^.!?\n]{0,30}"
    r"\b(got|get|receiv\w*|arriv\w*|came|come|reach\w*|deliver\w*)\b"
    r"|\b(missing|stolen|lost)\s+(parcel|package|order)\b|\bwrong (address|person|house)\b"
    r"|\bnahi (mila|aaya|pahuncha)\b|\bmila hi nahi\b", re.I)


def preprocess(raw: str) -> dict:
    """Normalize, sanitize, cap, and redact input while reporting key preprocessing flags."""
    text = unicodedata.normalize("NFKC", raw)
    text = "".join(c for c in text if c.isprintable() or c in "\n\t")
    text = re.sub(r"[ \t]+", " ", text).strip()
    truncated = len(text) > MAX_CHARS
    text = text[:MAX_CHARS]
    masked = mask_pii(text)
    return {"text": masked, "truncated": truncated, "pii_masked": masked != text,
            "injection": bool(INJECTION.search(text))}
