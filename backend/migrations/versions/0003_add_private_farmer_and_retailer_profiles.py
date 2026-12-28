"""add private farmer and retailer profiles

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-29 02:02:46.119151

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('farmer_profiles',
        sa.Column('village', sa.String(length=100), nullable=False),
        sa.Column('main_crop', sa.String(length=80), nullable=False),
        sa.Column('area_acres', sa.Numeric(precision=10, scale=3), nullable=True),
        sa.Column('account_id', sa.Uuid(), nullable=False),
        sa.Column('full_name', sa.String(length=100), nullable=False),
        sa.Column('district', sa.String(length=80), nullable=False),
        sa.Column('pin_code', sa.String(length=6), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.CheckConstraint('area_acres > 0', name='positive_area'),
        sa.ForeignKeyConstraint(['account_id'], ['urvi.accounts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('account_id'),
        schema='urvi'
    )
    op.create_table('profile_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('account_id', sa.Uuid(), nullable=False),
        sa.Column('role', sa.String(length=8), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('saved_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['account_id'], ['urvi.accounts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        schema='urvi'
    )
    op.create_index(op.f('ix_urvi_profile_events_account_id'), 'profile_events', ['account_id'], unique=False, schema='urvi')
    op.create_table('retailer_profiles',
        sa.Column('shop_name', sa.String(length=120), nullable=False),
        sa.Column('shop_address', sa.String(length=240), nullable=False),
        sa.Column('account_id', sa.Uuid(), nullable=False),
        sa.Column('full_name', sa.String(length=100), nullable=False),
        sa.Column('district', sa.String(length=80), nullable=False),
        sa.Column('pin_code', sa.String(length=6), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['account_id'], ['urvi.accounts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('account_id'),
        schema='urvi'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('retailer_profiles', schema='urvi')
    op.drop_index(op.f('ix_urvi_profile_events_account_id'), table_name='profile_events', schema='urvi')
    op.drop_table('profile_events', schema='urvi')
    op.drop_table('farmer_profiles', schema='urvi')
