"""Photos customers attach to a ticket (damage evidence), and a status for "waiting for the customer".

Images are kept in the database (BYTEA) so the demo needs no file storage; size and type are checked
before they are stored.

Revision ID: 0004
"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

STATUSES = "'OPEN','ANALYZING','RESOLVED','PENDING_APPROVAL','ESCALATED','IN_PROGRESS','REOPENED','CLOSED'"


def upgrade() -> None:
    op.execute(f"""
    ALTER TABLE tickets DROP CONSTRAINT IF EXISTS tickets_status_check;
    ALTER TABLE tickets ADD CONSTRAINT tickets_status_check CHECK (status IN ({STATUSES},'AWAITING_CUSTOMER'));
    CREATE TABLE IF NOT EXISTS attachments (
      id BIGSERIAL PRIMARY KEY,
      ticket_id TEXT NOT NULL REFERENCES tickets(ticket_id) ON DELETE CASCADE,
      message_id BIGINT REFERENCES messages(id) ON DELETE SET NULL,
      filename TEXT,
      content_type TEXT NOT NULL,
      size_bytes INTEGER NOT NULL,
      sha256 TEXT NOT NULL,
      data BYTEA NOT NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );
    CREATE INDEX IF NOT EXISTS ix_attachments_ticket ON attachments(ticket_id);
    """)


def downgrade() -> None:
    op.execute(f"""
    DROP TABLE IF EXISTS attachments;
    UPDATE tickets SET status='OPEN' WHERE status='AWAITING_CUSTOMER';
    ALTER TABLE tickets DROP CONSTRAINT IF EXISTS tickets_status_check;
    ALTER TABLE tickets ADD CONSTRAINT tickets_status_check CHECK (status IN ({STATUSES}));
    """)
