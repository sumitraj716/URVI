"""record fertilizer sales

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-29 10:26:22.820254

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('sales',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('item_id', sa.Uuid(), nullable=False),
        sa.Column('stock_version', sa.Integer(), nullable=False),
        sa.Column('booking_id', sa.Uuid(), nullable=True),
        sa.Column('bags', sa.Integer(), nullable=False),
        sa.Column('price_inr', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('sold_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('bags > 0 AND price_inr > 0', name='positive_sale'),
        sa.ForeignKeyConstraint(['booking_id'], ['urvi.bookings.id'], ),
        sa.ForeignKeyConstraint(['item_id'], ['urvi.stock_items.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('booking_id'),
        sa.UniqueConstraint('item_id', 'stock_version', name='unique_sale_revision'),
        schema='urvi'
    )
    op.create_index(op.f('ix_urvi_sales_sold_at'), 'sales', ['sold_at'], unique=False, schema='urvi')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_urvi_sales_sold_at'), table_name='sales', schema='urvi')
    op.drop_table('sales', schema='urvi')
