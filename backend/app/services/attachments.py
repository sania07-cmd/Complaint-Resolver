"""Photos attached to tickets: checked by their bytes (not the name or the browser's claim), capped in size."""
import base64
import binascii
import hashlib

from sqlalchemy import text
from sqlalchemy.orm import Session

MAX_BYTES = 5 * 1024 * 1024
MAX_PER_TICKET = 6


class BadPhoto(ValueError):
    """The upload is not an accepted image; the message is safe to show the customer."""


def sniff(data: bytes) -> str | None:
    """Image type from the file's first bytes: JPEG, PNG or WebP only."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def decode(data_b64: str) -> tuple[bytes, str]:
    """Base64 (or a data: URL) -> (bytes, content type). Raises BadPhoto."""
    raw = data_b64.split(",", 1)[1] if data_b64.startswith("data:") else data_b64
    if len(raw) > MAX_BYTES * 4 // 3 + 8:
        raise BadPhoto("That photo is too large. Please use one under 5 MB.")
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        raise BadPhoto("That file couldn't be read. Please attach a JPG, PNG or WebP photo.") from None
    if len(data) > MAX_BYTES:
        raise BadPhoto("That photo is too large. Please use one under 5 MB.")
    ctype = sniff(data)
    if ctype is None:
        raise BadPhoto("Only JPG, PNG or WebP photos can be attached.")
    return data, ctype


def save(db: Session, ticket_id: str, message_id: int | None, data: bytes, ctype: str, filename: str | None) -> int:
    """Store one photo on a ticket and return its id. Raises BadPhoto when the ticket already has the maximum."""
    n = db.execute(text("SELECT count(*) FROM attachments WHERE ticket_id=:t"), {"t": ticket_id}).scalar() or 0
    if n >= MAX_PER_TICKET:
        raise BadPhoto(f"This ticket already has {MAX_PER_TICKET} photos, which is the limit.")
    name = (filename or "photo")[:120]
    return db.execute(text("""INSERT INTO attachments (ticket_id, message_id, filename, content_type, size_bytes, sha256, data)
                              VALUES (:t,:m,:f,:c,:s,:h,:d) RETURNING id"""),
                      {"t": ticket_id, "m": message_id, "f": name, "c": ctype, "s": len(data),
                       "h": hashlib.sha256(data).hexdigest(), "d": data}).scalar()


def count(db: Session, ticket_id: str) -> int:
    return db.execute(text("SELECT count(*) FROM attachments WHERE ticket_id=:t"), {"t": ticket_id}).scalar() or 0
