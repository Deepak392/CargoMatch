"""Let catalogue imports retire vehicles without removing dispatch history."""
from alembic import op

revision = '0012'
down_revision = '0011'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint('dispatch_driver_vehicle_id_fkey', 'dispatch_driver', type_='foreignkey')


def downgrade():
    op.create_foreign_key('dispatch_driver_vehicle_id_fkey', 'dispatch_driver', 'vehicle', ['vehicle_id'], ['vehicle_id'],
                          postgresql_not_valid=True)
