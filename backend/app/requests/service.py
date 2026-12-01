"""Transport requests (D-03). A request records interest in one provider from a stored run; it is not a booking.
Status changes after SUBMITTED are admin-only; accept/confirm need an evidence note (e.g. 'confirmed by phone 1 Dec')."""
import re
import secrets
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select

from app.db.recommendation_models import recommendation_run
from app.db.request_models import transport_request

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
            'notes': ['This is a request for provider contact, not a confirmed booking.',
                      'Synthetic providers are fictional; requests to them are never sent anywhere.']}


def create(engine, run_id, provider_id, contact=None, note=None, explanation_id=None, acknowledge_unconfirmed=False):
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
               'created_at': now, 'updated_at': now}
        c.execute(transport_request.insert().values(**row))
        return public(row)


def get(engine, reference):
    with engine.connect() as c:
        row = c.execute(select(transport_request).where(transport_request.c.reference == reference.upper())).mappings().first()
    if row is None:
        raise RequestError(404, 'REQUEST_NOT_FOUND', 'No request with this reference.')
    return public(row)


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
