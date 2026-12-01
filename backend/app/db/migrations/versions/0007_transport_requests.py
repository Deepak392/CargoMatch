"""Phase 7: transport_request (D-03 status machine). Inline (frozen)."""
from alembic import op
import sqlalchemy as sa

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'transport_request',
        sa.Column('request_id', sa.Text(), primary_key=True),
        sa.Column('reference', sa.Text(), nullable=False, unique=True),
        sa.Column('run_id', sa.Text(), sa.ForeignKey('recommendation_run.run_id'), nullable=False),
        sa.Column('shipment_id', sa.Text(), nullable=False),
        sa.Column('provider_id', sa.Text(), nullable=False),
        sa.Column('provider_outcome', sa.Text(), nullable=False),
        sa.Column('explanation_id', sa.Text()),
        sa.Column('contact', sa.JSON()),
        sa.Column('note', sa.Text()),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('history', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('SUBMITTED','UNDER_REVIEW','PROVIDER_ACCEPTED','PROVIDER_DECLINED','BOOKING_CONFIRMED','CLOSED')",
                           name='ck_request_status'),
        sa.CheckConstraint("provider_outcome IN ('eligible','unconfirmed')", name='ck_request_outcome'),
    )
    op.create_index('ix_transport_request_run_id', 'transport_request', ['run_id'])


def downgrade():
    op.drop_index('ix_transport_request_run_id', table_name='transport_request')
    op.drop_table('transport_request')
