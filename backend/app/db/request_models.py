import sqlalchemy as s
from app.db.base import metadata
from app.db.recommendation_models import recommendation_run  # noqa: F401

STATUSES = ('SUBMITTED', 'UNDER_REVIEW', 'PROVIDER_ACCEPTED', 'PROVIDER_DECLINED', 'BOOKING_CONFIRMED', 'CLOSED')

transport_request = s.Table(
    'transport_request', metadata,
    s.Column('request_id', s.Text, primary_key=True),
    s.Column('reference', s.Text, nullable=False, unique=True),
    s.Column('run_id', s.Text, s.ForeignKey('recommendation_run.run_id'), nullable=False),
    s.Column('shipment_id', s.Text, nullable=False),
    s.Column('provider_id', s.Text, nullable=False),
    s.Column('provider_outcome', s.Text, nullable=False),
    s.Column('explanation_id', s.Text),
    s.Column('contact', s.JSON),
    s.Column('note', s.Text),
    s.Column('status', s.Text, nullable=False),
    s.Column('history', s.JSON, nullable=False),
    s.Column('created_at', s.DateTime(timezone=True), nullable=False),
    s.Column('updated_at', s.DateTime(timezone=True), nullable=False),
    s.CheckConstraint("status IN ('SUBMITTED','UNDER_REVIEW','PROVIDER_ACCEPTED','PROVIDER_DECLINED','BOOKING_CONFIRMED','CLOSED')",
                      name='ck_request_status'),
    s.CheckConstraint("provider_outcome IN ('eligible','unconfirmed')", name='ck_request_outcome'),
)
