"""Chennai dispatch pilot. No driver or shipment data are seeded."""
from alembic import op
import sqlalchemy as sa

revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None


def upgrade():
    time = sa.DateTime(timezone=True)
    op.create_table(
        'dispatch_driver',
        sa.Column('driver_id', sa.Text, primary_key=True),
        sa.Column('name', sa.Text, nullable=False),
        sa.Column('vehicle_id', sa.Text, sa.ForeignKey('vehicle.vehicle_id'), unique=True, nullable=False),
        *(sa.Column(key, sa.Boolean, nullable=False) for key in ('opted_in', 'available')),
        *(sa.Column(key, sa.Float, nullable=False) for key in ('lat', 'lon')),
        *(sa.Column(key, time, nullable=False) for key in ('location_at', 'available_until')),
        sa.Column('capabilities', sa.JSON, nullable=False),
    )
    op.create_table(
        'dispatch_job',
        sa.Column('reference', sa.Text, sa.ForeignKey('transport_request.reference'), primary_key=True),
        sa.Column('shipment_id', sa.Text, sa.ForeignKey('shipment_request.shipment_id'), unique=True, nullable=False),
        *(sa.Column(key, sa.Float, nullable=False) for key in ('pickup_lat', 'pickup_lon', 'delivery_lat', 'delivery_lon')),
        *(sa.Column(key, time, nullable=False) for key in ('pickup_from', 'pickup_by', 'delivery_from', 'delivery_by')),
        *(sa.Column(key, sa.Integer, nullable=False) for key in ('loading_minutes', 'unloading_minutes')),
    )
    op.create_table(
        'dispatch_offer',
        sa.Column('offer_id', sa.Text, primary_key=True),
        sa.Column('reference', sa.Text, sa.ForeignKey('dispatch_job.reference'), nullable=False),
        sa.Column('driver_id', sa.Text, sa.ForeignKey('dispatch_driver.driver_id'), nullable=False),
        sa.Column('status', sa.Text, nullable=False),
        sa.Column('plan', sa.JSON, nullable=False),
        *(sa.Column(key, time, nullable=False) for key in ('created_at', 'expires_at', 'updated_at')),
        sa.Column('note', sa.Text),
        sa.CheckConstraint("status in ('offered','accepted','declined','expired','completed','cancelled')", name='ck_dispatch_offer_status'),
    )
    for key in ('reference', 'driver_id'):
        op.create_index(f'ix_dispatch_active_{key}', 'dispatch_offer', [key], unique=True,
                        postgresql_where=sa.text("status in ('offered','accepted')"))


def downgrade():
    for table in ('dispatch_offer', 'dispatch_job', 'dispatch_driver'):
        op.drop_table(table)
