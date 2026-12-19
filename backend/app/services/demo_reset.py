"""Reset demo data: put the live store back to its seeded state, without rebuilding anything.

Clears every ticket, message, proposed action, voucher and audit entry, and reloads the store
tables (users, orders, payments, shipments, refunds, ...) from the CSVs. Ticket and refund
numbers restart (T-5531, RF-8800). The policy text is reloaded from the files. Kept as they are: the frozen golden copy used by
the evaluation, the AI model settings, and the LLM cache (so a pre-warm survives).

The audit log is append-only during normal use; a reset is the one deliberate exception, and the
new chain starts with a DEMO_RESET entry naming who did it.
"""
import psycopg

from app.services.audit import record_raw
from seeds.seed import TABLES, load_csvs, load_policies, pg_url

APP_TABLES = ["attachments", "audit_log", "vouchers", "proposed_actions", "messages", "tickets"]


class Busy(Exception):
    """Another connection held a table for too long; nothing was changed."""


def reset(actor: str) -> dict:
    """Run the reset in one transaction; nothing changes if any step fails."""
    tables = ", ".join(f"public.{t}" for t in APP_TABLES + list(reversed(TABLES)))
    with psycopg.connect(pg_url()) as conn, conn.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout = '10s'")      # fail clearly instead of hanging
        try:
            cur.execute(f"TRUNCATE {tables} RESTART IDENTITY CASCADE")
        except psycopg.errors.LockNotAvailable:
            raise Busy("The database is busy (another request or session is using the store tables). "
                       "Nothing was changed; try again in a few seconds.") from None
        cur.execute("ALTER SEQUENCE ticket_seq RESTART WITH 5531")
        cur.execute("ALTER SEQUENCE refund_seq RESTART WITH 8800")
        load_csvs(cur, schemas=("public",))
        cur.execute("TRUNCATE policy_chunks RESTART IDENTITY")   # reload policy text so citations match the files
        load_policies(cur)
        record_raw(cur, actor, None, "DEMO_RESET", {"tables": APP_TABLES + TABLES})
        conn.commit()
    return {"ok": True, "cleared": APP_TABLES, "reloaded": TABLES}
