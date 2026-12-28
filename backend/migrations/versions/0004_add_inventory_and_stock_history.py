"""add inventory and stock history

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-29 02:13:41.641688

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('stock_items',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('owner_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('name_key', sa.String(), nullable=False),
        sa.Column('bag_kg', sa.Numeric(precision=7, scale=3), nullable=False),
        sa.Column('bags', sa.Integer(), nullable=False),
        sa.Column('threshold', sa.Integer(), nullable=False),
        sa.Column('price_inr', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('shared_profile_version', sa.Integer(), nullable=True),
        sa.Column('archived', sa.Boolean(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.CheckConstraint('bag_kg > 0 AND bags >= 0 AND threshold >= 0', name='stock_bounds'),
        sa.CheckConstraint('price_inr > 0', name='positive_price'),
        sa.ForeignKeyConstraint(['owner_id'], ['urvi.accounts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('owner_id', 'name_key', 'bag_kg', name='unique_shop_pack'),
        schema='urvi'
    )
    op.create_table('stock_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('item_id', sa.Uuid(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('action', sa.String(length=20), nullable=False),
        sa.Column('delta', sa.Integer(), nullable=False),
        sa.Column('balance', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(length=160), nullable=False),
        sa.Column('saved_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['item_id'], ['urvi.stock_items.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('item_id', 'version', name='unique_stock_revision'),
        schema='urvi'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('stock_events', schema='urvi')
    op.drop_table('stock_items', schema='urvi')
