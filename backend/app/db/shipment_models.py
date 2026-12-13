import sqlalchemy as s
from app.db.base import metadata
from app.db.account_models import account

shipment = s.Table(
    'shipment_request', metadata,
    s.Column('shipment_id', s.Text, primary_key=True),
    s.Column('created_at', s.DateTime(timezone=True), nullable=False),
    s.Column('result', s.JSON, nullable=False),
    s.Column('owner_id', s.Text, s.ForeignKey(account.c.google_subject)),
)
s.Index('ix_shipment_request_owner_created', shipment.c.owner_id, shipment.c.created_at)
