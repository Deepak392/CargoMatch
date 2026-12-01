from alembic import op
import sqlalchemy as sa
revision='0003'
down_revision='0002'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('shipment_request',sa.Column('shipment_id',sa.Text(),primary_key=True),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),sa.Column('result',sa.JSON(),nullable=False))

def downgrade():
    op.drop_table('shipment_request')
