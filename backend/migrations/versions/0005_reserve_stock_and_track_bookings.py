"""reserve stock and track bookings

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-29 02:26:03.483863

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('bookings',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('farmer_id', sa.Uuid(), nullable=False),
        sa.Column('item_id', sa.Uuid(), nullable=False),
        sa.Column('bags', sa.Integer(), nullable=False),
        sa.Column('price_inr', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('shop_name', sa.String(length=120), nullable=False),
        sa.Column('district', sa.String(length=80), nullable=False),
        sa.Column('pin_code', sa.String(length=6), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('pickup_code', sa.String(length=12), nullable=True),
        sa.Column('instructions', sa.String(length=240), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(status = 'ready') = (pickup_code IS NOT NULL)", name='ready_code'),
        sa.CheckConstraint("status IN ('pending','accepted','ready','cancelled','rejected','collected')", name='booking_status'),
        sa.CheckConstraint('bags > 0', name='positive_booking_bags'),
        sa.ForeignKeyConstraint(['farmer_id'], ['urvi.accounts.id'], ),
        sa.ForeignKeyConstraint(['item_id'], ['urvi.stock_items.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('pickup_code'),
        schema='urvi'
    )
    op.create_index(op.f('ix_urvi_bookings_farmer_id'), 'bookings', ['farmer_id'], unique=False, schema='urvi')
    op.create_index(op.f('ix_urvi_bookings_item_id'), 'bookings', ['item_id'], unique=False, schema='urvi')
    op.create_index('unique_active_booking', 'bookings', ['farmer_id', 'item_id'], unique=True, schema='urvi', postgresql_where=sa.text("status IN ('pending','accepted','ready')"))
    op.create_table('booking_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('booking_id', sa.Uuid(), nullable=False),
        sa.Column('actor_id', sa.Uuid(), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('saved_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['actor_id'], ['urvi.accounts.id'], ),
        sa.ForeignKeyConstraint(['booking_id'], ['urvi.bookings.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('booking_id', 'status', name='unique_booking_event'),
        schema='urvi'
    )
    op.add_column('stock_items', sa.Column('reserved', sa.Integer(), server_default='0', nullable=False), schema='urvi')
    op.create_check_constraint(
        "valid_reservation", "stock_items",
        "reserved >= 0 AND bags + reserved <= 1000000000", schema="urvi",
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Do not silently discard held stock when rolling back.
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM urvi.stock_items WHERE reserved > 0) THEN
            RAISE EXCEPTION 'Resolve active bookings before downgrade';
          END IF;
        END $$;
    """)
    op.drop_constraint("valid_reservation", "stock_items", schema="urvi", type_="check")
    op.drop_column('stock_items', 'reserved', schema='urvi')
    op.drop_table('booking_events', schema='urvi')
    op.drop_index('unique_active_booking', table_name='bookings', schema='urvi', postgresql_where=sa.text("status IN ('pending','accepted','ready')"))
    op.drop_index(op.f('ix_urvi_bookings_item_id'), table_name='bookings', schema='urvi')
    op.drop_index(op.f('ix_urvi_bookings_farmer_id'), table_name='bookings', schema='urvi')
    op.drop_table('bookings', schema='urvi')
