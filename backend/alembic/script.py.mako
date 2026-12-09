"""${message}

Revision ID: ${up_revision}

Template used by Alembic to generate revision modules.
"""
from alembic import op

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}


def upgrade() -> None:
    """Apply the schema changes generated for this revision."""
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    """Reverse the schema changes generated for this revision."""
    ${downgrades if downgrades else "pass"}
