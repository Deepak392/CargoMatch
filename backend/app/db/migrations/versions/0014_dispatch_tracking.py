"""Store pickup progress and the latest fix for an active tracking session."""
from alembic import op
import sqlalchemy as sa

revision = '0014'
down_revision = '0013'
branch_labels = None
depends_on = None


def upgrade():
    time = sa.DateTime(timezone=True)
    op.add_column('dispatch_offer', sa.Column('picked_up_at', time))
    op.create_table(
        'dispatch_tracking',
        sa.Column('offer_id', sa.Text, sa.ForeignKey('dispatch_offer.offer_id', ondelete='CASCADE'), primary_key=True),
        sa.Column('session_id', sa.Text, nullable=False),
        sa.Column('lat', sa.Float, nullable=False),
        sa.Column('lon', sa.Float, nullable=False),
        sa.Column('location_at', time, nullable=False),
    )


def downgrade():
    op.drop_table('dispatch_tracking')
    op.drop_column('dispatch_offer', 'picked_up_at')
