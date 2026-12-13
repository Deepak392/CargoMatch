import sqlalchemy as s
from app.db.base import metadata
from app.db.account_models import account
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
    s.Column('owner_id', s.Text, s.ForeignKey(account.c.google_subject)),
    s.CheckConstraint("status IN ('SUBMITTED','UNDER_REVIEW','PROVIDER_ACCEPTED','PROVIDER_DECLINED','BOOKING_CONFIRMED','CLOSED')",
                      name='ck_request_status'),
    s.CheckConstraint("provider_outcome IN ('eligible','unconfirmed')", name='ck_request_outcome'),
)
s.Index('ix_transport_request_owner_created', transport_request.c.owner_id, transport_request.c.created_at)

provider_invitation = s.Table(
    'provider_invitation', metadata,
    s.Column('reference', s.Text, s.ForeignKey(transport_request.c.reference, ondelete='CASCADE'), primary_key=True),
    s.Column('token_hash', s.Text, nullable=False, unique=True),
    s.Column('expires_at', s.DateTime(timezone=True), nullable=False),
    s.Column('response', s.JSON),
)

push_subscription = s.Table(
    'push_subscription', metadata,
    s.Column('endpoint_hash', s.String(64), primary_key=True),
    s.Column('owner_id', s.Text, s.ForeignKey(account.c.google_subject, ondelete='CASCADE'), nullable=False, index=True),
    s.Column('subscription', s.JSON, nullable=False),
    s.Column('created_at', s.DateTime(timezone=True), nullable=False),
)
