"""Persist OAuth attempts and customer sessions on standalone deployments."""

from alembic import op
import sqlalchemy as sa

revision = '0017'
down_revision = '0016'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'account_state',
        sa.Column('key', sa.Text(), primary_key=True),
        sa.Column('value', sa.Text(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_account_state_expires_at', 'account_state', ['expires_at'])


def downgrade():
    op.drop_index('ix_account_state_expires_at', table_name='account_state')
    op.drop_table('account_state')
