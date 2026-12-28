"""Establish the application namespace before creating domain tables."""

from alembic import op
from sqlalchemy.schema import CreateSchema, DropSchema

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(CreateSchema("urvi"))


def downgrade() -> None:
    # Refuse to remove the schema if it still contains any objects.
    op.execute(DropSchema("urvi", cascade=False))
