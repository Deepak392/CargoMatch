import os
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
import httpx
from fastapi.testclient import TestClient
from fastapi import Request
from sqlalchemy import delete, select, update

from app.dispatch import optimizer as opt
from app.main import app
from app.recommendation.model import Shipment


def edge(driver, request, minutes):
    return opt.Candidate(driver, request, minutes * 60, 1000, 300, '', '')


def test_batch_improves_pickup_time_and_prioritizes_feasible_match_count():
    edges = [edge('D1', 'A', 4), edge('D1', 'B', 6), edge('D2', 'A', 5), edge('D2', 'B', 25)]
    assert sum(x.pickup_seconds for x in opt.greedy(edges, ['A', 'B'])) == 29 * 60
    assert {(x.driver_id, x.reference) for x in opt.optimize(edges)} == {('D1', 'B'), ('D2', 'A')}
    assert sum(x.pickup_seconds for x in opt.optimize(edges)) == 11 * 60
    assert len(opt.optimize([edge('D1', 'A', 1), edge('D1', 'B', 9), edge('D2', 'A', 9)])) == 2


def test_candidate_requires_fresh_location_vehicle_fit_and_road_feasibility(monkeypatch):
    now = datetime.now(timezone.utc)
    driver = dict(driver_id='D1', provider_id='P1', opted_in=True, available=True, location_at=now,
                  lat=13.03, lon=80.23, available_until=now + timedelta(hours=2), capabilities=['ENCLOSED_TRANSPORT'],
                  enclosed='yes', payload_kg=200, cargo_len_cm=200, cargo_wid_cm=100, cargo_hgt_cm=100)
    job = dict(reference='A', provider_id='P1', pickup_lat=13.04, pickup_lon=80.24, delivery_lat=13.06,
               delivery_lon=80.25, pickup_from=now + timedelta(minutes=10), pickup_by=now + timedelta(minutes=30),
               delivery_from=now, delivery_by=now + timedelta(hours=1), loading_minutes=5, unloading_minutes=10)
    shipment = Shipment('ship', 'SERVERS', 2, 40, (60, 45, 20), 'pickup', 'destination', ('ENCLOSED_TRANSPORT',))

    def matrix(_, points, sources, destinations):
        assert points == [(13.03, 80.23), (13.04, 80.24), (13.06, 80.25)]
        assert list(sources) == [0, 1] and list(destinations) == [1, 2]
        return [[300, 500], [0, 600]], [[1300, 2000], [0, 4000]]

    monkeypatch.setattr(opt, 'route_matrix', matrix)
    matches = opt.candidates('router', [driver], [job], {'A': shipment}, now)
    assert matches == [opt.Candidate('D1', 'A', 300, 1300, 600, (now + timedelta(minutes=10)).isoformat(),
                                     (now + timedelta(minutes=25)).isoformat())]
    for bad in ({'location_at': now - timedelta(minutes=11)}, {'available': False}, {'provider_id': 'P2'},
                {'capabilities': []}, {'enclosed': 'unknown'}, {'payload_kg': 10}, {'lat': 15.0}):
        assert not opt.candidates('router', [{**driver, **bad}], [job], {'A': shipment}, now)
    assert not opt.candidates('router', [driver], [{**job, 'delivery_by': now + timedelta(minutes=30)}],
                              {'A': shipment}, now)


def test_admin_authorization(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, 'admin_token', 'dispatch-test-admin')
    with TestClient(app) as client:
        assert client.get('/api/v1/admin/dispatch').status_code == 401
        assert client.post('/api/v1/admin/dispatch/preview').status_code == 401


def test_road_matrix_rejects_only_legs_with_distant_waypoints(monkeypatch):
    request = httpx.Request('GET', 'http://router/table')
    reply = {
        'code': 'Ok', 'durations': [[5, 10], [15, 20]], 'distances': [[100, 200], [300, 400]],
        'sources': [{'distance': 4}, {'distance': 500.5}],
        'destinations': [{'distance': 2}, {'distance': 750}],
    }
    monkeypatch.setattr(opt.httpx, 'get', lambda *args, **kwargs: httpx.Response(200, json=reply, request=request))
    assert opt.route_matrix('http://router', [(13.0, 80.2)] * 2, [0, 1], [0, 1]) == (
        [[5, None], [None, None]], [[100, None], [None, None]],
    )


def test_traffic_duration_skips_provider_fallback(monkeypatch):
    from app.dispatch import traffic

    monkeypatch.setattr(traffic.settings, 'google_routes_api_key', 'test-routing-key')
    request = httpx.Request('POST', 'https://routes.googleapis.com/directions/v2:computeRoutes')
    result = {'routes': [{'duration': '127.2s'}]}
    def send(url, *, json, headers, timeout):
        assert json['routingPreference'] == 'TRAFFIC_AWARE'
        assert headers['X-Goog-FieldMask'] == 'routes.duration,fallbackInfo'
        return httpx.Response(200, json=result, request=request)

    monkeypatch.setattr(traffic.httpx, 'post', send)
    point = {'lat': 13.02, 'lng': 80.22}
    assert traffic.road_duration(point, point) == 128
    result['fallbackInfo'] = {'routingMode': 'FALLBACK_TRAFFIC_UNAWARE'}
    assert traffic.road_duration(point, point) is None


@pytest.mark.skipif(os.getenv('CARGOMATCH_LIVE_TESTS') != '1', reason='requires migrated PostgreSQL')
def test_dispatch_lifecycle_with_rollback(monkeypatch):
    from app.api.routes import dispatch as api
    from app.api.routes import catalogue_admin, requests as request_api
    from app.core.accounts import current_account
    from app.core.config import settings
    from app.db.base import metadata
    from app.db.account_models import account
    from app.db.data_models import provider, provider_route, vehicle
    from app.db.dispatch_models import dispatch_offer, dispatch_tracking
    from app.db.recommendation_models import recommendation_run
    from app.db.request_models import transport_request
    from app.db.session import engine
    from app.db.shipment_models import shipment

    monkeypatch.setattr(settings, 'admin_token', 'dispatch-test-admin')
    monkeypatch.setattr(settings, 'dispatch_osrm_url', 'http://unused')
    monkeypatch.setattr(settings, 'dispatch_intercity_enabled', False)
    headers = {'Authorization': 'Bearer dispatch-test-admin'}
    base = '/api/v1/admin/dispatch'
    suffix = uuid4().hex[:8].upper()
    ref = 'CM-' + suffix
    pid, vid, sid, rid, driver_id = ('PRV-R-' + suffix, 'test-v-' + suffix, 'test-s-' + suffix, 'test-r-' + suffix, 'TEST-' + suffix)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    iso = lambda minutes: (now + timedelta(minutes=minutes)).isoformat()
    customer = {'X-Test-Account': 'owner-' + suffix}

    def matrix(_url, points, sources, destinations):
        if len(points) == 2:
            assert points[0] in ((13.03, 80.23), (13.031, 80.231))
            return ([[121.2 if points[1] == (13.04, 80.24) else 310]], [[650]])
        return [[120] * len(destinations) for _ in sources], [[650] * len(destinations) for _ in sources]

    def test_account(request: Request):
        subject = request.headers.get('X-Test-Account')
        return {'google_subject': subject} if subject else None

    monkeypatch.setattr(opt, 'route_matrix', matrix)
    monkeypatch.setitem(app.dependency_overrides, current_account, test_account)

    with engine.connect() as c:
        # API transactions join this test connection so every fixture and side effect rolls back.
        class TestEngine:
            def connect(self):
                return nullcontext(c)

            begin = connect

        monkeypatch.setattr(api, 'engine', TestEngine())
        monkeypatch.setattr(request_api, 'engine', TestEngine())
        monkeypatch.setattr(catalogue_admin, 'engine', TestEngine())
        source_id = c.execute(select(provider.c.source_id).limit(1)).scalar_one()
        category = c.execute(select(metadata.tables['vehicle_category'].c.code).limit(1)).scalar_one()
        c.execute(provider.insert().values(provider_id=pid, name=pid, normalized_name=pid, description='Isolated test',
                                           record_status='active', data_status='source_listed', source_id=source_id, last_updated_at=now))
        c.execute(vehicle.insert().values(vehicle_id=vid, provider_id=pid, vehicle_category=category, enclosed='yes',
                                          air_suspension='unknown', payload_kg=500, cargo_len_cm=200, cargo_wid_cm=150,
                                          cargo_hgt_cm=150, source_id=source_id, data_status='provider_supplied', observed_at=now))
        c.execute(shipment.insert().values(shipment_id=sid, created_at=now, result={'shipment': {
            'cargo_category': 'SERVERS', 'quantity': 1, 'total_weight_kg': 25, 'dimensions_cm': [60, 45, 20],
            'pickup_locality_id': 'chennai', 'destination_locality_id': 'chennai',
            'required_capabilities': [], 'preferred_capabilities': [],
        }}))
        c.execute(recommendation_run.insert().values(run_id=rid, shipment_id=sid, created_at=now, strategy='HYBRID',
                                                    config_version='test', mode='real', as_of=now.date(), result={}, latency_ms={}))
        c.execute(account.insert().values(google_subject=customer['X-Test-Account'], email='test@example.test', name='Test account'))
        c.execute(transport_request.insert().values(request_id=ref, reference=ref, run_id=rid, shipment_id=sid, provider_id=pid,
                                                   provider_outcome='eligible', status='SUBMITTED',
                                                   history=[], created_at=now, updated_at=now, owner_id=customer['X-Test-Account']))
        with TestClient(app) as client:
            queue = '/api/v1/admin/requests'
            assert client.get(queue).status_code == 401
            assert any(row['reference'] == ref for row in client.get(queue + '?status=SUBMITTED', headers=headers).json()['items'])
            invitations = f'{queue}/{ref}/provider-link'
            first_token = client.post(invitations, headers=headers).json()['token']
            second_token = client.post(invitations, headers=headers).json()['token']
            response_path = '/api/v1/provider-response'
            provider_auth = {'Authorization': 'Bearer ' + second_token}
            assert client.get(response_path, headers={'Authorization': 'Bearer ' + first_token}).status_code == 404
            view = client.get(response_path, headers=provider_auth)
            assert view.json()['can_reply'] and 'contact' not in view.json()
            assert view.headers['cache-control'] == 'no-store'
            reply = {'decision': 'accept', 'note': 'Available with enclosed vehicle.', 'quote_inr': 2300,
                     'available_from': now.date().isoformat()}
            assert client.post(response_path, headers=provider_auth, json=reply).status_code == 204
            assert client.post(response_path, headers=provider_auth, json=reply).status_code == 409
            assert client.get('/api/v1/requests/' + ref, headers=customer).json()['provider_reply'] == reply
            assert any(row['reference'] == ref for row in client.get(queue + '?status=PROVIDER_ACCEPTED', headers=headers).json()['items'])
            confirmation = '/api/v1/requests/' + ref + '/confirm-quote'
            assert client.post(confirmation, headers={'X-Test-Account': 'other-account'}).status_code == 404
            assert client.post(confirmation, headers=customer).json()['status'] == 'BOOKING_CONFIRMED'
            assert client.post(confirmation, headers=customer).status_code == 409
            catalogue = '/api/v1/admin/catalogue/' + pid
            assert client.post(catalogue + '/sources', headers=headers, json={
                'title': 'Public source for test', 'url': 'https://example.test/services',
            }).status_code == 201
            assert client.post(catalogue + '/vehicles', headers=headers, json={
                'vehicle_category': category, 'enclosed': 'yes', 'payload_kg': 500, 'cargo_len_cm': 210,
                'cargo_wid_cm': 140, 'cargo_hgt_cm': 140, 'confirmation': 'Isolated test verification record',
            }).status_code == 201

            def post(path, payload, status=200):
                response = client.post(base + path, json=payload, headers=headers)
                assert response.status_code == status, response.text
                return response.json()

            desk = client.get(base, headers=headers)
            assert desk.status_code == 200, desk.text
            assert desk.headers['cache-control'] == 'no-store'
            identity = {'driver_id': driver_id, 'vehicle_id': vid, 'name': 'Test driver', 'capabilities': []}
            link = post('/check-in-links', identity, 201)
            driver_auth = {'Authorization': 'Bearer ' + link['token']}
            checkin_path = '/api/v1/driver/check-in'
            tracking_path = f'/api/v1/requests/{ref}/tracking'
            assert client.get(tracking_path).status_code == 401
            assert client.get(tracking_path, headers={'X-Test-Account': 'other-account'}).status_code == 404
            assert client.get(tracking_path, headers=customer).json() == {'stage': 'unavailable'}
            assert client.get(checkin_path).status_code == 401
            assert client.get(checkin_path, headers=driver_auth).json()['available_until'] is None
            location = {'lat': 13.03, 'lon': 80.23, 'accuracy_m': 30, 'location_at': iso(-1),
                        'available_until': iso(120), 'opted_in': True}
            assert client.post(checkin_path, headers=driver_auth, json={**location, 'opted_in': False}).status_code == 422
            assert client.post(checkin_path, headers=driver_auth, json={**location, 'location_at': iso(-5)}).status_code == 422
            checked = client.post(checkin_path, headers=driver_auth, json=location)
            assert checked.status_code == 200, checked.text
            assert checked.headers['cache-control'] == 'no-store'
            assert checked.json()['available_until']
            assert client.post(checkin_path + '/stop', headers=driver_auth).status_code == 204
            assert client.get(checkin_path, headers=driver_auth).status_code == 401
            desk = client.get(base, headers=headers).json()
            assert any(x['driver_id'] == driver_id and not x['available'] for x in desk['drivers'])
            roster = post('/drivers', {'driver_id': driver_id, 'vehicle_id': vid, 'name': 'Test driver', 'opted_in': True,
                                       'available': True, 'lat': 13.03, 'lon': 80.23, 'location_at': iso(-1),
                                       'available_until': iso(120), 'capabilities': []})
            assert any(x['driver_id'] == driver_id for x in roster['drivers'])
            next_link = post('/check-in-links', identity, 201)
            driver_auth = {'Authorization': 'Bearer ' + next_link['token']}
            assert client.post(checkin_path, headers=driver_auth, json=location).status_code == 200
            post('/jobs', {'reference': ref, 'pickup_lat': 13.04, 'pickup_lon': 80.24, 'delivery_lat': 13.06,
                           'delivery_lon': 80.25, 'pickup_from': iso(-1), 'pickup_by': iso(20),
                           'delivery_from': iso(0), 'delivery_by': iso(60), 'loading_minutes': 5, 'unloading_minutes': 5})
            preview = post('/preview', {})
            assert any(x['reference'] == ref and x['driver_id'] == driver_id for x in preview['suggestions'])
            offer_input = {'reference': ref, 'driver_id': driver_id}
            first = next(x for x in post('/offers', offer_input)['offers'] if x['reference'] == ref)
            assert first['status'] == 'offered'
            assert client.get(checkin_path, headers=driver_auth).json()['pending_offer']['offer_id'] == first['offer_id']
            assert client.post(checkin_path + '/offers/' + first['offer_id'], json={'action': 'decline'}).status_code == 401
            assert client.post(checkin_path, headers=driver_auth, json=location).status_code == 409
            post('/check-in-links', identity, 409)
            post('/offers', offer_input, 409)
            assert client.post(checkin_path + '/offers/' + first['offer_id'], headers=driver_auth, json={'action': 'decline'}).status_code == 200
            assert all(x['reference'] != ref for x in post('/preview', {})['suggestions'])
            c.execute(update(dispatch_offer).where(dispatch_offer.c.offer_id == first['offer_id'])
                      .values(updated_at=now - timedelta(minutes=31)))
            expiring = next(x for x in post('/offers', offer_input)['offers'] if x['reference'] == ref and x['status'] == 'offered')
            c.execute(update(dispatch_offer).where(dispatch_offer.c.offer_id == expiring['offer_id'])
                      .values(expires_at=now - timedelta(seconds=1)))
            assert any(x['reference'] == ref for x in post('/preview', {})['suggestions'])
            second = next(x for x in post('/offers', offer_input)['offers'] if x['reference'] == ref and x['status'] == 'offered')
            fix = {'offer_id': second['offer_id'], 'lat': 13.03, 'lon': 80.23, 'accuracy_m': 20,
                   'location_at': datetime.now(timezone.utc).isoformat()}
            sharing = checkin_path + '/tracking'
            assert client.post(sharing + '/start', headers=driver_auth, json=fix).status_code == 409
            assert client.post(checkin_path + '/offers/' + second['offer_id'], headers=driver_auth, json={'action': 'accept'}).status_code == 200
            assert client.get(checkin_path, headers=driver_auth).json()['tracking_offer_id'] == second['offer_id']
            assert client.get(tracking_path, headers=customer).json() == {'stage': 'pickup'}
            assert client.post(sharing + '/start', json=fix).status_code == 401
            assert client.post(sharing + '/start', headers=driver_auth, json={**fix, 'offer_id': first['offer_id']}).status_code == 409
            started = client.post(sharing + '/start', headers=driver_auth, json=fix)
            assert started.status_code == 201, started.text
            response = client.get(tracking_path, headers=customer)
            assert response.headers['cache-control'] == 'no-store'
            assert response.json()['driver'] == {'lat': 13.03, 'lng': 80.23}
            assert response.json()['eta_seconds'] == 122
            session = {'offer_id': fix['offer_id'], **started.json()}
            updated = {**fix, **session, 'lat': 13.031, 'lon': 80.231,
                       'location_at': datetime.now(timezone.utc).isoformat()}
            assert client.post(sharing + '/update', headers=driver_auth, json=updated).status_code == 204
            post('/offers/' + second['offer_id'], {'action': 'pickup'})
            response = client.get(tracking_path, headers=customer).json()
            assert response['stage'] == 'delivery' and response['eta_seconds'] == 310
            assert response['driver'] == {'lat': 13.031, 'lng': 80.231}
            c.execute(update(dispatch_tracking).where(dispatch_tracking.c.offer_id == second['offer_id'])
                      .values(location_at=now - timedelta(minutes=2)))
            assert client.get(tracking_path, headers=customer).json() == {'stage': 'delivery'}
            assert client.post(sharing + '/stop', headers=driver_auth, json=session).status_code == 204
            assert client.post(sharing + '/update', headers=driver_auth, json=updated).status_code == 409
            assert client.post(sharing + '/start', headers=driver_auth, json=fix).status_code == 201
            assert client.get(tracking_path, headers=customer).json()['eta_seconds'] == 310
            assert client.post(checkin_path + '/stop', headers=driver_auth).status_code == 204
            assert client.get(tracking_path, headers=customer).json() == {'stage': 'delivery'}
            post('/offers/' + second['offer_id'], {'action': 'complete'})
            assert client.get(tracking_path, headers=customer).json() == {'stage': 'delivered'}
            assert client.get('/api/v1/requests/' + ref, headers=customer).json()['dispatch_progress'] == 'delivered'
            assert all(x['reference'] != ref for x in post('/preview', {})['suggestions'])
            assert c.execute(select(transport_request.c.status).where(transport_request.c.reference == ref)).scalar_one() == 'BOOKING_CONFIRMED'
            c.execute(delete(vehicle).where(vehicle.c.vehicle_id == vid))
            desk = client.get(base, headers=headers).json()
            assert not any(x['vehicle_id'] == vid for x in desk['vehicles'])
            assert any(x['driver_id'] == driver_id for x in desk['drivers'])
            stored = c.execute(select(shipment.c.result).where(shipment.c.shipment_id == sid)).scalar_one()
            c.execute(update(shipment).where(shipment.c.shipment_id == sid).values(
                result={**stored, 'shipment': {**stored['shipment'], 'destination_locality_id': 'bengaluru'}}))
            c.execute(provider_route.insert().values(route_id='TEST-' + suffix, provider_id=pid, origin_city_id='chennai',
                      destination_city_id='bengaluru', scope='Test corridor', source_id=source_id,
                      data_status='source_listed', observed_at=now))
            assert not api.supported_shipment(c, {'provider_id': pid, 'shipment_id': sid})
            monkeypatch.setattr(settings, 'dispatch_intercity_enabled', True)
            assert api.supported_shipment(c, {'provider_id': pid, 'shipment_id': sid})
