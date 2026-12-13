"""Account-owned browser push subscriptions."""
from alembic import op
import sqlalchemy as sa

revision = '0016'
down_revision = '0015'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'push_subscription',
        sa.Column('endpoint_hash', sa.String(64), primary_key=True),
        sa.Column('owner_id', sa.Text, sa.ForeignKey('user_account.google_subject', ondelete='CASCADE'), nullable=False),
        sa.Column('subscription', sa.JSON, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_push_subscription_owner_id', 'push_subscription', ['owner_id'])


def downgrade():
    op.drop_table('push_subscription')
