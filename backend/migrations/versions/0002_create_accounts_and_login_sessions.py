"""create accounts and login sessions

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-29 01:53:47.617302

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('accounts',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('username', sa.String(length=40), nullable=False),
        sa.Column('password_hash', sa.String(), nullable=False),
        sa.Column('role', sa.Enum('kisan', 'vyapari', name='account_role', native_enum=False, create_constraint=True, schema='urvi'), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('username'),
        schema='urvi'
    )
    op.create_table('login_sessions',
        sa.Column('token_digest', sa.LargeBinary(), nullable=False),
        sa.Column('account_id', sa.Uuid(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['account_id'], ['urvi.accounts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('token_digest'),
        schema='urvi'
    )
    op.create_index(op.f('ix_urvi_login_sessions_account_id'), 'login_sessions', ['account_id'], unique=False, schema='urvi')
    op.create_index(op.f('ix_urvi_login_sessions_expires_at'), 'login_sessions', ['expires_at'], unique=False, schema='urvi')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_urvi_login_sessions_expires_at'), table_name='login_sessions', schema='urvi')
    op.drop_index(op.f('ix_urvi_login_sessions_account_id'), table_name='login_sessions', schema='urvi')
    op.drop_table('login_sessions', schema='urvi')
    op.drop_table('accounts', schema='urvi')
