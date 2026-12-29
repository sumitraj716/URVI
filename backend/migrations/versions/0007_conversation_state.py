"""Session-bound agent continuations and reviews."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("session_digest", sa.LargeBinary(), primary_key=True),
        sa.Column("role", sa.String(8), nullable=False),
        sa.Column("turn_id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("state", JSONB(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.ForeignKeyConstraint(["session_digest"], ["urvi.login_sessions.token_digest"],
                                ondelete="CASCADE"),
        schema="urvi",
    )


def downgrade() -> None:
    op.drop_table("conversations", schema="urvi")
