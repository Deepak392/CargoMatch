import sqlalchemy as s
from app.db.base import metadata
from app.db.recommendation_models import recommendation_run  # noqa: F401

explanation_record = s.Table(
    'explanation_record', metadata,
    s.Column('explanation_id', s.Text, primary_key=True),
    s.Column('run_id', s.Text, s.ForeignKey('recommendation_run.run_id'), nullable=False, index=True),
    s.Column('created_at', s.DateTime(timezone=True), nullable=False),
    s.Column('provider_ids', s.JSON, nullable=False),
    s.Column('mode', s.Text, nullable=False),
    s.Column('question', s.Text),
    s.Column('prompt_version', s.Text, nullable=False),
    s.Column('model', s.Text),
    s.Column('status', s.Text, nullable=False),
    s.Column('evidence_package', s.JSON, nullable=False),
    s.Column('raw_output', s.Text),
    s.Column('output', s.JSON, nullable=False),
    s.Column('validation_report', s.JSON, nullable=False),
    s.Column('latency_ms', s.JSON, nullable=False),
    s.CheckConstraint("status IN ('grounded','partially_grounded','fallback')", name='ck_expl_status'),
    s.CheckConstraint("mode IN ('explain','compare')", name='ck_expl_mode'),
)
