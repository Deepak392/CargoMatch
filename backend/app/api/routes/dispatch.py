"""Admin-only coordinator tools for the Chennai single-shipment dispatch pilot."""
import hashlib
import secrets
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from math import ceil, isfinite
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings
from app.core.accounts import TOKEN, current_account, owner_id
from app.core.security import require_admin
from app.db.data_models import listed_provider, locality, provider, provider_route, vehicle
from app.db.dispatch_models import active_offer, dispatch_driver as drivers, dispatch_job as jobs, dispatch_offer as offers
from app.db.dispatch_models import dispatch_checkin as checkins
from app.db.dispatch_models import dispatch_tracking as tracking
from app.db.request_models import transport_request as requests
from app.db.session import engine
from app.dispatch import optimizer
from app.dispatch.traffic import traffic_eta
from app.dispatch.optimizer import LOCATION_TTL, LOOKAHEAD, RoutingUnavailable, candidates, greedy, optimize, schedule
from app.recommendation.service import load_shipment
from app.requests.push import notify_request

router = APIRouter(prefix='/api/v1/admin/dispatch', tags=['dispatch'], dependencies=[Depends(require_admin)])
driver_router = APIRouter(prefix='/api/v1/driver/check-in', tags=['dispatch'])
tracking_router = APIRouter(prefix='/api/v1/requests', tags=['dispatch'])
READY = ('PROVIDER_ACCEPTED', 'BOOKING_CONFIRMED')
DRIVER_LIMIT, JOB_LIMIT = 40, 25
OFFER_TTL = timedelta(minutes=2)
TRACKING_TTL = timedelta(seconds=60)
Ref = Annotated[str, Field(pattern=r'^CM-[A-Z0-9]{8}$')]
Lat = Annotated[float, Field(ge=-90, le=90)]
Lon = Annotated[float, Field(ge=-180, le=180)]


class DispatchBody(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class DriverIdentity(DispatchBody):
    driver_id: str = Field(pattern=r'^[A-Z0-9][A-Z0-9_-]{1,39}$')
    vehicle_id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=2, max_length=100)
    capabilities: list[Annotated[str, Field(pattern=r'^[A-Z0-9_]{1,80}$')]] = Field(max_length=50)


class DriverUpdate(DriverIdentity):
    available: bool
    opted_in: bool
    lat: Lat
    lon: Lon
    location_at: AwareDatetime
    available_until: AwareDatetime


class DriverFix(DispatchBody):
    lat: Lat
    lon: Lon
    accuracy_m: float = Field(ge=0, le=300)
    location_at: AwareDatetime
    available_until: AwareDatetime
    opted_in: Literal[True]


class TrackingOffer(DispatchBody):
    offer_id: str = Field(min_length=1, max_length=40)


class TrackingSession(TrackingOffer):
    session_id: str = Field(pattern='^' + TOKEN.pattern + '$')


class TrackingFix(TrackingOffer):
    lat: Lat
    lon: Lon
    accuracy_m: float = Field(ge=0, le=300)
    location_at: AwareDatetime


class TrackingUpdate(TrackingFix, TrackingSession):
    pass


class TrackingStart(TrackingFix):
    traffic_opt_in: bool = False


class JobUpdate(DispatchBody):
    reference: Ref
    pickup_lat: Lat
    pickup_lon: Lon
    delivery_lat: Lat
    delivery_lon: Lon
    pickup_from: AwareDatetime
    pickup_by: AwareDatetime
    delivery_from: AwareDatetime
    delivery_by: AwareDatetime
    loading_minutes: int = Field(ge=0, le=180)
    unloading_minutes: int = Field(ge=0, le=180)

    @model_validator(mode='after')
    def valid_windows(self):
        if self.pickup_from >= self.pickup_by or self.delivery_from >= self.delivery_by or self.pickup_from >= self.delivery_by:
            raise ValueError('Pickup and delivery windows must have valid start and end times.')
        return self


class CreateOffer(DispatchBody):
    reference: Ref
    driver_id: str = Field(min_length=1, max_length=80)


class ResolveOffer(DispatchBody):
    action: Literal['accept', 'decline', 'pickup', 'complete', 'cancel']
    note: str = Field(default='', max_length=400)

    @model_validator(mode='after')
    def acceptance_note(self):
        if self.action == 'accept' and len(self.note) < 10:
            raise ValueError('Record how the driver confirmed the assignment.')
        return self


class DriverOfferReply(DispatchBody):
    action: Literal['accept', 'decline']


def error(status, code, message):
    return HTTPException(status, detail={'code': code, 'message': message})


def lock(connection):
    # Serialize coordinator writes. The database also enforces one active offer per job and driver.
    connection.execute(text('select pg_advisory_xact_lock(423082171)'))
    now = datetime.now(timezone.utc)
    connection.execute(offers.update().where(offers.c.status == 'offered', offers.c.expires_at <= now)
                       .values(status='expired', updated_at=now))
    return now


def vehicle_query(now):
    return select(vehicle.c.vehicle_id, vehicle.c.provider_id, provider.c.name.label('provider_name'),
                  vehicle.c.vehicle_category, vehicle.c.enclosed, vehicle.c.payload_kg,
                  vehicle.c.cargo_len_cm, vehicle.c.cargo_wid_cm, vehicle.c.cargo_hgt_cm).select_from(vehicle).join(
        provider, vehicle.c.provider_id == provider.c.provider_id
    ).where(listed_provider(), vehicle.c.data_status == 'provider_supplied',
            vehicle.c.observed_at.between(now - timedelta(days=180), now),
            vehicle.c.payload_kg.is_not(None), vehicle.c.cargo_len_cm.is_not(None),
            vehicle.c.cargo_wid_cm.is_not(None), vehicle.c.cargo_hgt_cm.is_not(None))


def driver_query(now):
    eligible = vehicle_query(now).subquery()
    return select(drivers, *(c for c in eligible.c if c.key != 'vehicle_id')).join(
        eligible, eligible.c.vehicle_id == drivers.c.vehicle_id)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def checkin_token(authorization: str | None = Header(None)):
    scheme, _, token = (authorization or '').partition(' ')
    if scheme.lower() != 'bearer' or not TOKEN.fullmatch(token):
        raise error(401, 'CHECKIN_LINK_INVALID', 'Open the private check-in link you received from your coordinator.')
    return token_hash(token)


def load_checkin(connection, digest, now):
    row = connection.execute(select(checkins).where(checkins.c.token_hash == digest, checkins.c.expires_at > now)).mappings().first()
    if not row:
        raise error(401, 'CHECKIN_LINK_EXPIRED', 'This check-in link has expired or been replaced. Ask your coordinator for another link.')
    return row


def tracking_assignment(connection, checkin, now):
    return connection.execute(select(offers.c.offer_id).join(requests, offers.c.reference == requests.c.reference)
                              .join(drivers, offers.c.driver_id == drivers.c.driver_id).where(
        offers.c.driver_id == checkin['driver_id'], offers.c.status == 'accepted',
        drivers.c.vehicle_id == checkin['vehicle_id'], drivers.c.opted_in, drivers.c.available,
        drivers.c.available_until > now, requests.c.status.in_(READY), requests.c.owner_id.is_not(None),
    )).scalar_one_or_none()


def ensure_vehicle_free(connection, driver_id, vehicle_id):
    if connection.execute(select(drivers.c.driver_id).where(
        drivers.c.vehicle_id == vehicle_id, drivers.c.driver_id != driver_id
    )).first():
        raise error(409, 'VEHICLE_IN_ROSTER', 'This vehicle is already assigned to another driver in the pilot roster.')


@router.post('/check-in-links', status_code=201)
def create_checkin(body: DriverIdentity):
    token = secrets.token_urlsafe(32)
    with engine.begin() as c:
        now = lock(c)
        if c.execute(vehicle_query(now).where(vehicle.c.vehicle_id == body.vehicle_id)).first() is None:
            raise error(422, 'VEHICLE_UNCONFIRMED', 'Choose a vehicle with current specifications confirmed by its provider.')
        ensure_vehicle_free(c, body.driver_id, body.vehicle_id)
        if c.execute(select(checkins.c.driver_id).where(
            checkins.c.vehicle_id == body.vehicle_id, checkins.c.driver_id != body.driver_id, checkins.c.expires_at > now
        )).first():
            raise error(409, 'VEHICLE_INVITED', 'This vehicle already has a check-in link for another driver.')
        if c.execute(select(offers.c.offer_id).where(active_offer, offers.c.driver_id == body.driver_id)).first():
            raise error(409, 'DRIVER_RESERVED', 'Resolve this driver’s active offer or assignment before issuing a new link.')
        expires_at = now + timedelta(hours=12)
        values = {**body.model_dump(exclude={'driver_id'}), 'token_hash': token_hash(token), 'expires_at': expires_at}
        stmt = insert(checkins).values(driver_id=body.driver_id, **values)
        c.execute(stmt.on_conflict_do_update(index_elements=[checkins.c.driver_id], set_=values))
        c.execute(drivers.update().where(drivers.c.driver_id == body.driver_id).values(available=False))
    return {'token': token, 'expires_at': expires_at, 'portal_origin': settings.driver_portal_origin.rstrip('/') or None}


@driver_router.get('')
def get_checkin(digest=Depends(checkin_token)):
    now = datetime.now(timezone.utc)
    with engine.connect() as c:
        row = load_checkin(c, digest, now)
        allowed_vehicle = c.execute(vehicle_query(now).where(vehicle.c.vehicle_id == row['vehicle_id'])).mappings().first()
        if not allowed_vehicle:
            raise error(409, 'VEHICLE_UNCONFIRMED', 'Your coordinator needs to confirm this vehicle again.')
        driver = c.execute(select(drivers).where(drivers.c.driver_id == row['driver_id'],
                                                 drivers.c.vehicle_id == row['vehicle_id'])).mappings().first()
        assignment = tracking_assignment(c, row, now)
        pending = c.execute(select(offers.c.offer_id, offers.c.reference, offers.c.expires_at, offers.c.plan)
                            .join(requests, requests.c.reference == offers.c.reference).where(
            offers.c.driver_id == row['driver_id'], offers.c.status == 'offered', offers.c.expires_at > now,
            requests.c.status.in_(READY),
        )).mappings().first() if driver and driver['available'] and driver['opted_in'] else None
    return {'name': row['name'], 'provider': allowed_vehicle['provider_name'], 'expires_at': row['expires_at'],
            'available_until': driver['available_until'] if driver and driver['available'] else None,
            'tracking_offer_id': assignment, 'pending_offer': dict(pending) if pending else None,
            'traffic_eta_available': bool(settings.google_routes_api_key)}


@driver_router.post('')
def check_in(body: DriverFix, digest=Depends(checkin_token)):
    with engine.begin() as c:
        now = lock(c)
        row = load_checkin(c, digest, now)
        if not now - timedelta(minutes=2) <= body.location_at <= now + timedelta(seconds=30):
            raise error(422, 'LOCATION_STALE', 'Refresh your location and check that your device clock is correct.')
        if not now < body.available_until <= row['expires_at']:
            raise error(422, 'CHECKIN_SHIFT_INVALID', 'Choose a shift end before this check-in link expires.')
        if c.execute(vehicle_query(now).where(vehicle.c.vehicle_id == row['vehicle_id'])).first() is None:
            raise error(409, 'VEHICLE_UNCONFIRMED', 'Your coordinator needs to confirm this vehicle again.')
        ensure_vehicle_free(c, row['driver_id'], row['vehicle_id'])
        if c.execute(select(offers.c.offer_id).where(active_offer, offers.c.driver_id == row['driver_id'])).first():
            raise error(409, 'DRIVER_RESERVED', 'Your coordinator is handling an active assignment. Contact them before changing your check-in.')
        values = {**body.model_dump(exclude={'accuracy_m'}), 'location_at': min(body.location_at, now),
                  'available': True, **{key: row[key] for key in ('name', 'vehicle_id', 'capabilities')}}
        stmt = insert(drivers).values(driver_id=row['driver_id'], **values)
        c.execute(stmt.on_conflict_do_update(index_elements=[drivers.c.driver_id], set_=values,
                                           where=drivers.c.location_at <= values['location_at']))
    return get_checkin(digest)


@driver_router.post('/stop', status_code=204)
def stop_checkin(digest=Depends(checkin_token)):
    with engine.begin() as c:
        now = lock(c)
        row = load_checkin(c, digest, now)
        revoke(c, row['driver_id'], now)


def tracking_values(body, now):
    if not now - TRACKING_TTL < body.location_at <= now + timedelta(seconds=30):
        raise error(422, 'LOCATION_STALE', 'Wait for a fresh phone location and try again.')
    return {'lat': body.lat, 'lon': body.lon, 'location_at': min(body.location_at, now)}


def require_tracking_assignment(c, digest, offer_id, now):
    checkin = load_checkin(c, digest, now)
    if tracking_assignment(c, checkin, now) != offer_id:
        raise error(409, 'TRACKING_UNAVAILABLE', 'Live tracking is no longer available for this assignment.')


@driver_router.post('/tracking/start', status_code=201)
def start_tracking(body: TrackingStart, digest=Depends(checkin_token)):
    with engine.begin() as c:
        now = lock(c)
        require_tracking_assignment(c, digest, body.offer_id, now)
        session_id = secrets.token_urlsafe(32)
        values = {**tracking_values(body, now), 'session_id': session_id,
                  'traffic_opt_in': body.traffic_opt_in and bool(settings.google_routes_api_key)}
        stmt = insert(tracking).values(offer_id=body.offer_id, **values)
        c.execute(stmt.on_conflict_do_update(index_elements=[tracking.c.offer_id], set_=values))
    return {'session_id': session_id}


@driver_router.post('/tracking/update', status_code=204)
def update_tracking(body: TrackingUpdate, digest=Depends(checkin_token)):
    with engine.begin() as c:
        now = lock(c)
        require_tracking_assignment(c, digest, body.offer_id, now)
        match = (tracking.c.offer_id == body.offer_id) & (tracking.c.session_id == body.session_id)
        if c.execute(select(tracking.c.offer_id).where(match)).scalar_one_or_none() is None:
            raise error(409, 'TRACKING_ENDED', 'Start a new sharing session to resume live tracking.')
        values = tracking_values(body, now)
        c.execute(tracking.update().where(match, tracking.c.location_at < values['location_at']).values(**values))


@driver_router.post('/tracking/stop', status_code=204)
def stop_tracking(body: TrackingSession, digest=Depends(checkin_token)):
    with engine.begin() as c:
        now = lock(c)
        checkin = load_checkin(c, digest, now)
        owned = select(offers.c.offer_id).where(offers.c.driver_id == checkin['driver_id'])
        c.execute(tracking.delete().where(tracking.c.offer_id.in_(owned), tracking.c.offer_id == body.offer_id,
                                          tracking.c.session_id == body.session_id))


def tracking_snapshot(c, reference, owner):
    now = datetime.now(timezone.utc)
    row = c.execute(select(
        requests.c.status.label('request_status'), offers.c.status.label('offer_status'), offers.c.picked_up_at,
        jobs.c.pickup_lat, jobs.c.pickup_lon, jobs.c.delivery_lat, jobs.c.delivery_lon, tracking.c.lat, tracking.c.lon,
        tracking.c.location_at, tracking.c.traffic_opt_in, tracking.c.session_id,
        drivers.c.opted_in, drivers.c.available, drivers.c.available_until, checkins.c.expires_at,
    ).select_from(requests.outerjoin(jobs, jobs.c.reference == requests.c.reference)
                  .outerjoin(offers, (offers.c.reference == jobs.c.reference) & offers.c.status.in_(('accepted', 'completed')))
                  .outerjoin(drivers, drivers.c.driver_id == offers.c.driver_id)
                  .outerjoin(checkins, (checkins.c.driver_id == drivers.c.driver_id) & (checkins.c.vehicle_id == drivers.c.vehicle_id))
                  .outerjoin(tracking, tracking.c.offer_id == offers.c.offer_id)).where(
        requests.c.reference == reference.upper(), requests.c.owner_id == owner,
    )).mappings().first()
    if row is None:
        raise error(404, 'REQUEST_NOT_FOUND', 'No request with this reference.')
    if row['offer_status'] == 'completed':
        return {'stage': 'delivered'}
    if row['offer_status'] != 'accepted' or row['request_status'] not in READY:
        return {'stage': 'unavailable'}
    stage = 'delivery' if row['picked_up_at'] else 'pickup'
    if not (row['opted_in'] and row['available'] and row['expires_at'] and row['expires_at'] > now
            and row['available_until'] > now and row['location_at'] and now - row['location_at'] < TRACKING_TTL):
        return {'stage': stage}
    return {'stage': stage, 'location_at': row['location_at'],
            'traffic_opt_in': row['traffic_opt_in'], 'tracking_session': row['session_id'],
            'driver': {'lat': row['lat'], 'lng': row['lon']},
            'pickup': {'lat': row['pickup_lat'], 'lng': row['pickup_lon']},
            'delivery': {'lat': row['delivery_lat'], 'lng': row['delivery_lon']}}


@tracking_router.get('/{reference}/tracking')
def customer_tracking(reference: str, user=Depends(current_account)):
    owner = owner_id(user)
    if owner is None:
        raise error(401, 'SIGN_IN_REQUIRED', 'Sign in to view live tracking for your shipment.')
    with engine.connect() as c:
        snapshot = tracking_snapshot(c, reference, owner)
        if 'driver' not in snapshot:
            return snapshot
    origin, destination = snapshot['driver'], snapshot[snapshot['stage']]
    seconds = traffic_eta(snapshot['tracking_session'], snapshot['stage'], origin, destination) if snapshot['traffic_opt_in'] else None
    traffic_aware = seconds is not None
    try:
        if seconds is None:
            times, _ = optimizer.route_matrix(settings.dispatch_osrm_url,
                                              [(point['lat'], point['lng']) for point in (origin, destination)], [0], [1])
            duration = times[0][0]
            if isinstance(duration, (int, float)) and isfinite(duration) and duration >= 0:
                seconds = ceil(duration)
    except RoutingUnavailable:
        pass
    # Sharing or trip progress can change while the road router is working.
    with engine.connect() as c:
        latest = tracking_snapshot(c, reference, owner)
    result = {**snapshot, 'eta_seconds': seconds, 'traffic_aware': traffic_aware} if latest == snapshot else latest
    return {key: value for key, value in result.items() if key not in ('traffic_opt_in', 'tracking_session')}


def revoke(connection, driver_id, now):
    connection.execute(tracking.delete().where(tracking.c.offer_id.in_(
        select(offers.c.offer_id).where(offers.c.driver_id == driver_id))))
    connection.execute(drivers.update().where(drivers.c.driver_id == driver_id).values(available=False, opted_in=False))
    connection.execute(offers.update().where(offers.c.driver_id == driver_id, offers.c.status == 'offered')
                       .values(status='cancelled', updated_at=now))
    connection.execute(checkins.delete().where(checkins.c.driver_id == driver_id))


@router.post('/check-in-links/{driver_id}/revoke')
def revoke_checkin(driver_id: str):
    with engine.begin() as c:
        now = lock(c)
        if not c.execute(select(checkins.c.driver_id).where(checkins.c.driver_id == driver_id)).first():
            raise error(404, 'CHECKIN_LINK_NOT_FOUND', 'This driver has no check-in link.')
        revoke(c, driver_id, now)
    return workspace()


def supported_shipment(connection, request):
    shipment = load_shipment(connection, request['shipment_id'])
    ids = {shipment.pickup_locality_id, shipment.destination_locality_id}
    cities = dict(connection.execute(select(locality.c.locality_id, locality.c.city_id)
                                    .where(locality.c.locality_id.in_(ids))).all())
    pickup = cities.get(shipment.pickup_locality_id)
    delivery = cities.get(shipment.destination_locality_id)
    if pickup == delivery == 'chennai':
        return True
    if not (settings.dispatch_intercity_enabled and settings.dispatch_osrm_url and
            (pickup, delivery) == ('chennai', 'bengaluru')):
        return False
    return connection.execute(select(provider_route.c.route_id).where(
        provider_route.c.provider_id == request['provider_id'], provider_route.c.origin_city_id == pickup,
        provider_route.c.destination_city_id == delivery,
        (provider_route.c.cargo_code.is_(None) | (provider_route.c.cargo_code == shipment.cargo_category)),
    ).limit(1)).scalar_one_or_none() is not None


@router.get('')
def workspace():
    now = datetime.now(timezone.utc)
    with engine.connect() as c:
        return {
            'router_configured': bool(settings.dispatch_osrm_url),
            'intercity_enabled': settings.dispatch_intercity_enabled and bool(settings.dispatch_osrm_url),
            'vehicles': [dict(row) for row in c.execute(vehicle_query(now).order_by(provider.c.name, vehicle.c.vehicle_id)).mappings()],
            'drivers': [dict(row) for row in c.execute(select(drivers).order_by(drivers.c.name)).mappings()],
            'checkins': [dict(row) for row in c.execute(select(
                checkins.c.driver_id, checkins.c.name, checkins.c.expires_at
            ).where(checkins.c.expires_at > now).order_by(checkins.c.expires_at)).mappings()],
            'jobs': [dict(row) for row in c.execute(select(jobs, requests.c.status.label('request_status'))
                     .join(requests).order_by(jobs.c.pickup_from.desc()).limit(100)).mappings()],
            'offers': [{**row, 'status': 'expired' if row['status'] == 'offered' and row['expires_at'] <= now else row['status']}
                       for row in c.execute(select(offers, drivers.c.name.label('driver_name')).join(drivers)
                                            .order_by(active_offer.desc(), offers.c.created_at.desc()).limit(100)).mappings()],
        }


@router.post('/drivers')
def save_driver(body: DriverUpdate):
    with engine.begin() as c:
        now = lock(c)
        if body.available and (not body.opted_in or body.location_at > now or body.available_until <= now):
            raise error(422, 'INVALID_DRIVER_AVAILABILITY', 'An available driver needs consent, a location timestamp and a current shift.')
        existing = c.execute(select(drivers).where(drivers.c.driver_id == body.driver_id)).mappings().first()
        if (body.available or not existing or existing['vehicle_id'] != body.vehicle_id) and c.execute(
            vehicle_query(now).where(vehicle.c.vehicle_id == body.vehicle_id)
        ).first() is None:
            raise error(422, 'VEHICLE_UNCONFIRMED', 'Choose a vehicle with current specifications confirmed by its provider.')
        ensure_vehicle_free(c, body.driver_id, body.vehicle_id)
        if existing and c.execute(select(offers.c.offer_id).where(active_offer, offers.c.driver_id == body.driver_id)).first():
            raise error(409, 'DRIVER_RESERVED', 'Resolve this driver’s active offer or assignment before editing availability.')
        values = body.model_dump(exclude={'driver_id'})
        stmt = insert(drivers).values(driver_id=body.driver_id, **values)
        c.execute(stmt.on_conflict_do_update(index_elements=[drivers.c.driver_id], set_=values))
        c.execute(checkins.delete().where(
            (checkins.c.driver_id == body.driver_id) | (checkins.c.vehicle_id == body.vehicle_id)))
    return workspace()


@router.post('/jobs')
def save_job(body: JobUpdate):
    with engine.begin() as c:
        now = lock(c)
        request = c.execute(select(requests).where(requests.c.reference == body.reference).with_for_update()).mappings().first()
        if not request or request['status'] not in READY:
            raise error(422, 'REQUEST_NOT_READY', 'Use a request already accepted by its provider or confirmed as a booking.')
        if not supported_shipment(c, request):
            raise error(422, 'OUTSIDE_DISPATCH_PILOT', 'Use a Chennai job or an advertised intercity route enabled for dispatch.')
        if body.pickup_by <= now:
            raise error(422, 'WINDOW_ELAPSED', 'The pickup window has already passed.')
        if c.execute(select(jobs.c.reference).where(jobs.c.shipment_id == request['shipment_id'],
                                                     jobs.c.reference != body.reference)).first():
            raise error(409, 'SHIPMENT_ALREADY_PREPARED', 'This shipment already has a prepared dispatch request.')
        if c.execute(select(offers.c.offer_id).where(
            offers.c.reference == body.reference, offers.c.status.in_(('offered', 'accepted', 'completed'))
        )).first():
            raise error(409, 'REQUEST_RESERVED', 'Resolve the active offer before editing. Completed dispatch jobs cannot be edited.')
        values = body.model_dump(exclude={'reference'})
        stmt = insert(jobs).values(reference=body.reference, shipment_id=request['shipment_id'], **values)
        c.execute(stmt.on_conflict_do_update(index_elements=[jobs.c.reference], set_=values))
    return workspace()


def read_candidates(c, now, reference=None, driver_id=None):
    busy = (offers.c.status == 'accepted') | ((offers.c.status == 'offered') & (offers.c.expires_at > now))
    taken = busy | (offers.c.status == 'completed')
    driver_rows = driver_query(now).where(
        drivers.c.available, drivers.c.opted_in, drivers.c.location_at.between(now - LOCATION_TTL, now),
        drivers.c.available_until > now, ~drivers.c.driver_id.in_(select(offers.c.driver_id).where(busy)),
    ).order_by(drivers.c.location_at.desc(), drivers.c.driver_id)
    job_rows = select(jobs, requests.c.provider_id).join(requests).where(
        requests.c.status.in_(READY), jobs.c.pickup_from <= now + LOOKAHEAD, jobs.c.pickup_by > now,
        ~jobs.c.reference.in_(select(offers.c.reference).where(taken)),
    ).order_by(jobs.c.pickup_by, requests.c.created_at, jobs.c.reference)
    if reference:
        job_rows = job_rows.where(jobs.c.reference == reference).with_for_update(of=requests)
        driver_rows = driver_rows.where(drivers.c.driver_id == driver_id)
    pending = c.execute(job_rows.limit(JOB_LIMIT + 1)).mappings().all()
    roster = c.execute(driver_rows.limit(DRIVER_LIMIT + 1)).mappings().all()
    declined = frozenset(tuple(row) for row in c.execute(select(offers.c.driver_id, offers.c.reference).where(
        offers.c.status == 'declined', offers.c.updated_at > now - LOOKAHEAD,
        offers.c.reference.in_([job['reference'] for job in pending]),
    )))
    return roster, pending, {job['reference']: load_shipment(c, job['shipment_id']) for job in pending}, declined


def find_edges(roster, pending, shipments, declined, now):
    try:
        return candidates(settings.dispatch_osrm_url, roster, pending, shipments, now, declined)
    except RoutingUnavailable as exc:
        raise error(503, 'DISPATCH_ROUTING_UNAVAILABLE', str(exc)) from exc


@router.post('/preview')
def preview():
    now = datetime.now(timezone.utc)
    with engine.connect() as c:
        roster, pending, shipments, declined = read_candidates(c, now)
    if len(roster) > DRIVER_LIMIT or len(pending) > JOB_LIMIT:
        raise error(409, 'DISPATCH_BATCH_LIMIT', f'This pilot supports {DRIVER_LIMIT} eligible drivers and {JOB_LIMIT} ready requests per batch.')
    edges = find_edges(roster, pending, shipments, declined, now)
    optimized = optimize(edges)
    baseline = greedy(edges, [job['reference'] for job in pending])
    assigned = {e.reference for e in optimized}
    feasible = {e.reference for e in edges}
    names = {driver['driver_id']: driver['name'] for driver in roster}
    return {'suggestions': [{**asdict(e), 'driver_name': names[e.driver_id]} for e in optimized],
            'unmatched': [{'reference': job['reference'], 'reason': 'Driver assigned to another job' if job['reference'] in feasible
                           else 'No compatible driver with a feasible road route and shift'} for job in pending if job['reference'] not in assigned],
            'drivers_considered': len(roster), 'jobs_considered': len(pending),
            'optimized': summarize(optimized), 'baseline': summarize(baseline)}


def summarize(edges):
    return {'matches': len(edges), 'pickup_seconds': sum(e.pickup_seconds for e in edges),
            'empty_meters': sum(e.pickup_meters for e in edges)}


@router.post('/offers')
def offer(body: CreateOffer):
    with engine.begin() as c:
        now = lock(c)
        roster, pending, shipments, declined = read_candidates(c, now, body.reference, body.driver_id)
        edges = find_edges(roster, pending, shipments, declined, now)
        if not edges:
            raise error(409, 'DISPATCH_PAIR_CHANGED', 'This driver and shipment are no longer a feasible pair. Run a new preview.')
        plan = asdict(edges[0])
        now = datetime.now(timezone.utc)
        times = schedule(roster[0], pending[0], now, plan['pickup_seconds'], plan['delivery_seconds'])
        expires_at = min(now + OFFER_TTL, roster[0]['location_at'] + LOCATION_TTL, pending[0]['pickup_by'])
        if not times or expires_at <= now:
            raise error(409, 'DISPATCH_PAIR_CHANGED', 'The shipment window or driver location changed. Run a new preview.')
        plan['pickup_at'], plan['delivery_at'] = times
        c.execute(offers.insert().values(offer_id=str(uuid4()), reference=body.reference, driver_id=body.driver_id,
                                         status='offered', plan=plan, created_at=now, updated_at=now, expires_at=expires_at))
    return workspace()


@router.post('/offers/{offer_id}')
def resolve_offer(offer_id: str, body: ResolveOffer, background: BackgroundTasks):
    with engine.begin() as c:
        now = lock(c)
        reference = apply_offer_action(c, now, offer_id, body)
    messages = {'accept': 'A driver accepted your shipment.', 'pickup': 'Your shipment was picked up.',
                'complete': 'Your shipment was marked delivered.', 'cancel': 'Your shipment assignment was cancelled.'}
    if reference and body.action in messages:
        background.add_task(notify_request, reference, messages[body.action])
    return workspace()


@driver_router.post('/offers/{offer_id}')
def reply_to_offer(offer_id: str, body: DriverOfferReply, background: BackgroundTasks, digest=Depends(checkin_token)):
    with engine.begin() as c:
        now = lock(c)
        invited = load_checkin(c, digest, now)
        reference = apply_offer_action(c, now, offer_id, ResolveOffer(action=body.action, note='Driver responded via private check-in link.'),
                                       driver_id=invited['driver_id'])
    if body.action == 'accept':
        background.add_task(notify_request, reference, 'A driver accepted your shipment.')
    return get_checkin(digest)


def apply_offer_action(c, now, offer_id, body, driver_id=None):
    query = select(offers).where(offers.c.offer_id == offer_id)
    if driver_id is not None:
        query = query.where(offers.c.driver_id == driver_id)
    row = c.execute(query).mappings().first()
    if row is None:
        raise error(404, 'OFFER_NOT_FOUND', 'Dispatch offer not found.')
    valid = {'offered': {'accept': 'accepted', 'decline': 'declined', 'cancel': 'cancelled'},
             'accepted': {'pickup': 'accepted', 'complete': 'completed', 'cancel': 'cancelled'}}
    next_status = valid.get(row['status'], {}).get(body.action)
    if not next_status:
        raise error(409, 'OFFER_CLOSED', 'This action is no longer available. Refresh the dispatch desk.')
    if body.action == 'accept':
        request = c.execute(select(requests.c.status).where(requests.c.reference == row['reference'])
                            .with_for_update()).scalar_one()
        driver = c.execute(driver_query(now).where(drivers.c.driver_id == row['driver_id'])).mappings().first()
        job = c.execute(select(jobs).where(jobs.c.reference == row['reference'])).mappings().one()
        plan = row['plan']
        if (request not in READY or not driver or not driver['available'] or not driver['opted_in']
            or now - driver['location_at'] > LOCATION_TTL
            or not schedule(driver, job, now, plan['pickup_seconds'], plan['delivery_seconds'])):
            raise error(409, 'OFFER_NOT_FEASIBLE', 'The offer no longer fits the shipment or driver’s shift. Cancel it and run a new preview.')
    if body.action == 'pickup':
        if row['picked_up_at'] is not None:
            return None
        c.execute(offers.update().where(offers.c.offer_id == offer_id, offers.c.picked_up_at.is_(None))
                  .values(picked_up_at=now, updated_at=now))
    else:
        c.execute(offers.update().where(offers.c.offer_id == offer_id)
                  .values(status=next_status, updated_at=now, **({'note': body.note} if body.note else {})))
    if next_status in ('completed', 'cancelled'):
        c.execute(tracking.delete().where(tracking.c.offer_id == offer_id))
    return row['reference']
