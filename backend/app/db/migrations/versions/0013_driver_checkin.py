"""Private driver check-in links scoped to one driver and vehicle."""
from alembic import op
import sqlalchemy as sa

revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'dispatch_checkin',
        sa.Column('driver_id', sa.Text, primary_key=True),
        sa.Column('vehicle_id', sa.Text, nullable=False),
        sa.Column('name', sa.Text, nullable=False),
        sa.Column('capabilities', sa.JSON, nullable=False),
        sa.Column('token_hash', sa.Text, unique=True, nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table('dispatch_checkin')
