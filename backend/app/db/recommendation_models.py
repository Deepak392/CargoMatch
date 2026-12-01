import sqlalchemy as s
from app.db.base import metadata
from app.db.shipment_models import shipment  # noqa: F401 (FK target registered)

recommendation_run = s.Table(
    'recommendation_run', metadata,
    s.Column('run_id', s.Text, primary_key=True),
    s.Column('shipment_id', s.Text, s.ForeignKey('shipment_request.shipment_id'), nullable=False, index=True),
    s.Column('created_at', s.DateTime(timezone=True), nullable=False),
    s.Column('strategy', s.Text, nullable=False),
    s.Column('config_version', s.Text, nullable=False),
    s.Column('mode', s.Text, nullable=False),
    s.Column('as_of', s.Date, nullable=False),
    s.Column('result', s.JSON, nullable=False),
    s.Column('latency_ms', s.JSON, nullable=False),
    s.CheckConstraint("strategy IN ('B0','B1','HYBRID')", name='ck_run_strategy'),
    s.CheckConstraint("mode IN ('real','synthetic')", name='ck_run_mode'),
)
