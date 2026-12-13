"""Coordinator dispatch roster, confirmed shipment details, and offers."""
import sqlalchemy as s

from app.db.base import metadata
from app.db.request_models import transport_request
from app.db.shipment_models import shipment

time = s.DateTime(timezone=True)
dispatch_driver = s.Table(
    'dispatch_driver', metadata,
    s.Column('driver_id', s.Text, primary_key=True),
    s.Column('name', s.Text, nullable=False),
    # Catalogue imports can retire a vehicle. Dispatch joins against current confirmed facts.
    s.Column('vehicle_id', s.Text, unique=True, nullable=False),
    s.Column('opted_in', s.Boolean, nullable=False),
    s.Column('available', s.Boolean, nullable=False),
    s.Column('lat', s.Float, nullable=False),
    s.Column('lon', s.Float, nullable=False),
    s.Column('location_at', time, nullable=False),
    s.Column('available_until', time, nullable=False),
    s.Column('capabilities', s.JSON, nullable=False),
)
dispatch_checkin = s.Table(
    'dispatch_checkin', metadata,
    s.Column('driver_id', s.Text, primary_key=True),
    s.Column('vehicle_id', s.Text, nullable=False),
    s.Column('name', s.Text, nullable=False),
    s.Column('capabilities', s.JSON, nullable=False),
    s.Column('token_hash', s.Text, unique=True, nullable=False),
    s.Column('expires_at', time, nullable=False),
)
dispatch_job = s.Table(
    'dispatch_job', metadata,
    s.Column('reference', s.Text, s.ForeignKey(transport_request.c.reference), primary_key=True),
    s.Column('shipment_id', s.Text, s.ForeignKey(shipment.c.shipment_id), unique=True, nullable=False),
    s.Column('pickup_lat', s.Float, nullable=False),
    s.Column('pickup_lon', s.Float, nullable=False),
    s.Column('delivery_lat', s.Float, nullable=False),
    s.Column('delivery_lon', s.Float, nullable=False),
    s.Column('pickup_from', time, nullable=False),
    s.Column('pickup_by', time, nullable=False),
    s.Column('delivery_from', time, nullable=False),
    s.Column('delivery_by', time, nullable=False),
    s.Column('loading_minutes', s.Integer, nullable=False),
    s.Column('unloading_minutes', s.Integer, nullable=False),
)
dispatch_offer = s.Table(
    'dispatch_offer', metadata,
    s.Column('offer_id', s.Text, primary_key=True),
    s.Column('reference', s.Text, s.ForeignKey(dispatch_job.c.reference), nullable=False),
    s.Column('driver_id', s.Text, s.ForeignKey(dispatch_driver.c.driver_id), nullable=False),
    s.Column('status', s.Text, nullable=False),
    s.Column('plan', s.JSON, nullable=False),
    s.Column('created_at', time, nullable=False),
    s.Column('expires_at', time, nullable=False),
    s.Column('updated_at', time, nullable=False),
    s.Column('picked_up_at', time),
    s.Column('note', s.Text),
    s.CheckConstraint("status in ('offered','accepted','declined','expired','completed','cancelled')", name='ck_dispatch_offer_status'),
)
active_offer = dispatch_offer.c.status.in_(('offered', 'accepted'))
for key in ('reference', 'driver_id'):
    s.Index(f'ix_dispatch_active_{key}', dispatch_offer.c[key], unique=True, postgresql_where=active_offer)

dispatch_tracking = s.Table(
    'dispatch_tracking', metadata,
    s.Column('offer_id', s.Text, s.ForeignKey(dispatch_offer.c.offer_id, ondelete='CASCADE'), primary_key=True),
    s.Column('session_id', s.Text, nullable=False),
    s.Column('lat', s.Float, nullable=False),
    s.Column('lon', s.Float, nullable=False),
    s.Column('location_at', time, nullable=False),
    s.Column('traffic_opt_in', s.Boolean, nullable=False, server_default=s.false()),
)
