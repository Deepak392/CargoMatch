"""Phase 6: explanation_record (evidence package, raw + validated output, validation report). Inline (frozen)."""
from alembic import op
import sqlalchemy as sa

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'explanation_record',
        sa.Column('explanation_id', sa.Text(), primary_key=True),
        sa.Column('run_id', sa.Text(), sa.ForeignKey('recommendation_run.run_id'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('provider_ids', sa.JSON(), nullable=False),
        sa.Column('mode', sa.Text(), nullable=False),
        sa.Column('question', sa.Text()),
        sa.Column('prompt_version', sa.Text(), nullable=False),
        sa.Column('model', sa.Text()),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('evidence_package', sa.JSON(), nullable=False),
        sa.Column('raw_output', sa.Text()),
        sa.Column('output', sa.JSON(), nullable=False),
        sa.Column('validation_report', sa.JSON(), nullable=False),
        sa.Column('latency_ms', sa.JSON(), nullable=False),
        sa.CheckConstraint("status IN ('grounded','partially_grounded','fallback')", name='ck_expl_status'),
        sa.CheckConstraint("mode IN ('explain','compare')", name='ck_expl_mode'),
    )
    op.create_index('ix_explanation_record_run_id', 'explanation_record', ['run_id'])


def downgrade():
    op.drop_index('ix_explanation_record_run_id', table_name='explanation_record')
    op.drop_table('explanation_record')
