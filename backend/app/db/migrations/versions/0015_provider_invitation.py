"""One private provider response invitation per request."""
from alembic import op
import sqlalchemy as sa

revision = '0015'
down_revision = '0014'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('dispatch_tracking', sa.Column('traffic_opt_in', sa.Boolean, nullable=False, server_default=sa.false()))
    op.create_table('provider_invitation',
                    sa.Column('reference', sa.Text, sa.ForeignKey('transport_request.reference', ondelete='CASCADE'), primary_key=True),
                    sa.Column('token_hash', sa.Text, nullable=False, unique=True),
                    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('response', sa.JSON))


def downgrade():
    op.drop_table('provider_invitation')
    op.drop_column('dispatch_tracking', 'traffic_opt_in')
