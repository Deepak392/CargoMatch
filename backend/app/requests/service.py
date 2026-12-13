"""Transport requests (D-03). A request records interest in one provider from a stored run; it is not a booking.
Status changes after SUBMITTED are admin-only; accept/confirm need an evidence note (e.g. 'confirmed by phone 1 Dec')."""
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import case, select
from sqlalchemy.dialects.postgresql import insert

from app.db.recommendation_models import recommendation_run
from app.db.request_models import provider_invitation, transport_request
from app.db.data_models import provider
from app.db.dispatch_models import dispatch_offer
from app.db.shipment_models import shipment

TRANSITIONS = {
    'SUBMITTED': {'UNDER_REVIEW', 'CLOSED'},
    'UNDER_REVIEW': {'PROVIDER_ACCEPTED', 'PROVIDER_DECLINED', 'CLOSED'},
    'PROVIDER_ACCEPTED': {'BOOKING_CONFIRMED', 'CLOSED'},
    'PROVIDER_DECLINED': {'CLOSED'},
    'BOOKING_CONFIRMED': {'CLOSED'},
    'CLOSED': set(),
}
NEEDS_EVIDENCE = {'PROVIDER_ACCEPTED', 'BOOKING_CONFIRMED'}
LABELS = {'SUBMITTED': 'Submitted', 'UNDER_REVIEW': 'Under review (provider contact pending)',
          'PROVIDER_ACCEPTED': 'Provider accepted', 'PROVIDER_DECLINED': 'Provider declined',
          'BOOKING_CONFIRMED': 'Booking confirmed', 'CLOSED': 'Closed'}
ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'   # no 0/O/1/I/L


class RequestError(Exception):
    def __init__(self, status, code, message, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


def new_reference():
    return 'CM-' + ''.join(secrets.choice(ALPHABET) for _ in range(8))


def mask(contact):
    if not contact:
        return None
    out = {}
    if contact.get('name'):
        out['name'] = contact['name'][0] + '…'
    if contact.get('email'):
        user, _, dom = contact['email'].partition('@')
        out['email'] = user[:1] + '…@' + dom
    if contact.get('phone'):
        out['phone'] = '…' + re.sub(r'\D', '', contact['phone'])[-3:]
    return out


def public(row):
    return {'reference': row['reference'], 'status': row['status'], 'status_label': LABELS[row['status']],
            'provider_id': row['provider_id'], 'provider_outcome': row['provider_outcome'], 'run_id': row['run_id'],
            'shipment_id': row['shipment_id'], 'explanation_id': row['explanation_id'], 'contact': mask(row['contact']),
            'created_at': str(row['created_at']), 'updated_at': str(row['updated_at']),
            'history': [{**h, 'label': LABELS[h['status']]} for h in row['history']],
            'next_statuses': sorted(TRANSITIONS[row['status']]),
            'notes': ['This records a contact request for coordinator review. A booking requires separate confirmation.']}


def create(engine, run_id, provider_id, contact=None, note=None, explanation_id=None, acknowledge_unconfirmed=False, *, owner_id=None):
    with engine.begin() as c:
        run = c.execute(select(recommendation_run).where(recommendation_run.c.run_id == run_id)).mappings().first()
        if run is None:
            raise RequestError(404, 'RUN_NOT_FOUND', 'Recommendation run not found.')
        res = run['result']
        outcome = 'eligible' if provider_id in {e['provider_id'] for e in res['eligible']} else \
            'unconfirmed' if provider_id in {e['provider_id'] for e in res['unconfirmed']} else None
        if outcome is None:
            excluded = provider_id in {e['provider_id'] for e in res['excluded']}
            raise RequestError(422, 'PROVIDER_EXCLUDED' if excluded else 'PROVIDER_NOT_IN_RUN',
                               'This provider failed a hard requirement for the shipment.' if excluded
                               else 'Provider is not part of this run.')
        if outcome == 'unconfirmed' and not acknowledge_unconfirmed:
            raise RequestError(422, 'UNCONFIRMED_NOT_ACKNOWLEDGED',
                               'This provider has undocumented requirements; acknowledge before requesting.')
        now = datetime.now(timezone.utc)
        row = {'request_id': str(uuid4()), 'reference': new_reference(), 'run_id': run_id, 'shipment_id': run['shipment_id'],
               'provider_id': provider_id, 'provider_outcome': outcome, 'explanation_id': explanation_id,
               'contact': contact or None, 'note': note, 'status': 'SUBMITTED',
               'history': [{'status': 'SUBMITTED', 'at': now.isoformat(), 'note': None, 'actor': 'requester'}],
               'created_at': now, 'updated_at': now, 'owner_id': owner_id}
        c.execute(transport_request.insert().values(**row))
        return public(row)


def get(engine, reference, *, owner_id=None, admin=False):
    with engine.connect() as c:
        row = c.execute(select(transport_request).where(transport_request.c.reference == reference.upper())).mappings().first()
        if row is None or (not admin and row['owner_id'] is not None and row['owner_id'] != owner_id):
            raise RequestError(404, 'REQUEST_NOT_FOUND', 'No request with this reference.')
        response = c.execute(select(provider_invitation.c.response).where(
            provider_invitation.c.reference == row['reference'])).scalar_one_or_none()
        offer = c.execute(select(dispatch_offer.c.status, dispatch_offer.c.picked_up_at).where(
            dispatch_offer.c.reference == row['reference'], dispatch_offer.c.status.in_(('accepted', 'completed'))
        ).order_by(dispatch_offer.c.updated_at.desc()).limit(1)).mappings().first()
    progress = ('delivered' if offer['status'] == 'completed' else 'delivery' if offer['picked_up_at'] else 'pickup') if offer else None
    return {**public(row), 'provider_reply': response, 'dispatch_progress': progress,
            'can_confirm_quote': bool(owner_id and owner_id == row['owner_id'] and row['status'] == 'PROVIDER_ACCEPTED'
                                      and response and response.get('quote_inr'))}


def provider_token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_provider_invitation(engine, reference):
    token = secrets.token_urlsafe(32)
    with engine.begin() as c:
        row = c.execute(select(transport_request).where(transport_request.c.reference == reference.upper())
                        .with_for_update()).mappings().first()
        if row is None:
            raise RequestError(404, 'REQUEST_NOT_FOUND', 'No request with this reference.')
        if row['status'] not in ('SUBMITTED', 'UNDER_REVIEW'):
            raise RequestError(409, 'PROVIDER_REPLY_CLOSED', 'This request can no longer receive a provider reply.')
        now = datetime.now(timezone.utc)
        if row['status'] == 'SUBMITTED':
            history = [*row['history'], {'status': 'UNDER_REVIEW', 'at': now.isoformat(), 'actor': 'admin', 'note': None}]
            c.execute(transport_request.update().where(transport_request.c.reference == row['reference']).values(
                status='UNDER_REVIEW', updated_at=now, history=history))
        expiry = now + timedelta(days=2)
        values = {'token_hash': provider_token_hash(token), 'expires_at': expiry, 'response': None}
        stmt = insert(provider_invitation).values(reference=row['reference'], **values)
        c.execute(stmt.on_conflict_do_update(index_elements=[provider_invitation.c.reference], set_=values))
    return {'token': token, 'expires_at': expiry}


def load_provider_invitation(c, token, *, lock=False):
    q = select(transport_request.c.reference, transport_request.c.status, transport_request.c.history,
               provider.c.name.label('provider'), shipment.c.result.label('shipment'),
               provider_invitation.c.response).select_from(transport_request).join(
        provider_invitation, provider_invitation.c.reference == transport_request.c.reference
    ).join(provider, provider.c.provider_id == transport_request.c.provider_id
           ).join(shipment, shipment.c.shipment_id == transport_request.c.shipment_id).where(
        provider_invitation.c.token_hash == provider_token_hash(token),
        provider_invitation.c.expires_at > datetime.now(timezone.utc))
    row = c.execute(q.with_for_update(of=transport_request) if lock else q).mappings().first()
    if row is None:
        raise RequestError(404, 'PROVIDER_LINK_EXPIRED', 'This provider link is invalid or expired.')
    return row


def provider_invitation_view(engine, token):
    with engine.connect() as c:
        row = load_provider_invitation(c, token)
    spec = row['shipment']['shipment']
    fields = ('cargo_category', 'quantity', 'total_weight_kg', 'dimensions_cm', 'pickup_locality_id',
              'destination_locality_id', 'required_capabilities')
    return {'reference': row['reference'], 'provider': row['provider'], 'can_reply': row['status'] == 'UNDER_REVIEW',
            'shipment': {key: spec.get(key) for key in fields}, 'response': row['response']}


def record_provider_reply(engine, token, reply):
    with engine.begin() as c:
        row = load_provider_invitation(c, token, lock=True)
        # Re-read after taking the parent row lock so a superseded invitation cannot respond.
        row = load_provider_invitation(c, token)
        if row['status'] != 'UNDER_REVIEW':
            raise RequestError(409, 'PROVIDER_REPLY_CLOSED', 'This request can no longer receive a provider reply.')
        status = 'PROVIDER_ACCEPTED' if reply['decision'] == 'accept' else 'PROVIDER_DECLINED'
        now = datetime.now(timezone.utc)
        history = [*row['history'], {'status': status, 'at': now.isoformat(), 'actor': 'provider', 'note': reply['note']}]
        c.execute(provider_invitation.update().where(provider_invitation.c.reference == row['reference'])
                  .values(response=reply))
        c.execute(transport_request.update().where(transport_request.c.reference == row['reference'])
                  .values(status=status, updated_at=now, history=history))
        return row['reference']


def work_queue(engine, status=None, offset=0, limit=25):
    t = transport_request
    priority = case((t.c.status.in_(('SUBMITTED', 'UNDER_REVIEW')), 0),
                    (t.c.status.in_(('PROVIDER_ACCEPTED', 'BOOKING_CONFIRMED')), 1), else_=2)
    statement = select(t.c.reference, t.c.status, t.c.provider_id, t.c.updated_at, provider.c.name.label('provider_name')
                       ).outerjoin(provider, t.c.provider_id == provider.c.provider_id)
    if status:
        statement = statement.where(t.c.status == status)
    with engine.connect() as c:
        rows = c.execute(statement.order_by(priority, t.c.updated_at.desc(), t.c.reference)
                         .offset(offset).limit(limit + 1)).mappings().all()
    return {'items': [{**row, 'status_label': LABELS[row['status']]} for row in rows[:limit]],
            'next_offset': offset + limit if len(rows) > limit else None}


def confirm_provider_quote(engine, reference, owner_id):
    with engine.begin() as c:
        row = c.execute(select(transport_request).where(transport_request.c.reference == reference.upper(),
                        transport_request.c.owner_id == owner_id).with_for_update()).mappings().first()
        if row is None:
            raise RequestError(404, 'REQUEST_NOT_FOUND', 'No request with this reference.')
        quote = c.execute(select(provider_invitation.c.response).where(
            provider_invitation.c.reference == row['reference'])).scalar_one_or_none()
        if row['status'] != 'PROVIDER_ACCEPTED' or not quote or not quote.get('quote_inr'):
            raise RequestError(409, 'QUOTE_UNAVAILABLE', 'There is no open provider quote for this request.')
        now = datetime.now(timezone.utc)
        status = 'BOOKING_CONFIRMED'
        history = [*row['history'], {'status': status, 'at': now.isoformat(), 'actor': 'requester',
                                   'note': f"Customer accepted the provider's INR {quote['quote_inr']} quote."}]
        c.execute(transport_request.update().where(transport_request.c.reference == row['reference'])
                  .values(status=status, history=history, updated_at=now))
    return get(engine, reference, owner_id=owner_id)


def transition(engine, reference, status, note):
    note = (note or '').strip() or None
    with engine.begin() as c:
        row = c.execute(select(transport_request).where(transport_request.c.reference == reference.upper())
                        .with_for_update()).mappings().first()
        if row is None:
            raise RequestError(404, 'REQUEST_NOT_FOUND', 'No request with this reference.')
        if status not in TRANSITIONS[row['status']]:
            raise RequestError(409, 'INVALID_TRANSITION', f"Cannot move from {row['status']} to {status}.",
                               [{'allowed': sorted(TRANSITIONS[row['status']])}])
        if status in NEEDS_EVIDENCE and (not note or len(note) < 10):
            raise RequestError(422, 'EVIDENCE_NOTE_REQUIRED', 'Accepting or confirming needs a note of how it was confirmed.')
        now = datetime.now(timezone.utc)
        history = list(row['history']) + [{'status': status, 'at': now.isoformat(), 'note': note, 'actor': 'admin'}]
        c.execute(transport_request.update().where(transport_request.c.request_id == row['request_id'])
                  .values(status=status, history=history, updated_at=now))
        return public({**row, 'status': status, 'history': history, 'updated_at': now})
