"""Phase 4: persisted recommendation runs. Table defined inline (frozen), not imported from models."""
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'recommendation_run',
        sa.Column('run_id', sa.Text(), primary_key=True),
        sa.Column('shipment_id', sa.Text(), sa.ForeignKey('shipment_request.shipment_id'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('strategy', sa.Text(), nullable=False),
        sa.Column('config_version', sa.Text(), nullable=False),
        sa.Column('mode', sa.Text(), nullable=False),
        sa.Column('as_of', sa.Date(), nullable=False),
        sa.Column('result', sa.JSON(), nullable=False),
        sa.Column('latency_ms', sa.JSON(), nullable=False),
        sa.CheckConstraint("strategy IN ('B0','B1','HYBRID')", name='ck_run_strategy'),
        sa.CheckConstraint("mode IN ('real','synthetic')", name='ck_run_mode'),
    )
    op.create_index('ix_recommendation_run_shipment_id', 'recommendation_run', ['shipment_id'])


def downgrade():
    op.drop_index('ix_recommendation_run_shipment_id', table_name='recommendation_run')
    op.drop_table('recommendation_run')
