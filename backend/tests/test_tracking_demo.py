from fastapi.testclient import TestClient

from app.api.routes.tracking_demo import DRIVER_BASES, road_data
from app.main import app


def test_estimate_uses_lowest_driver_pickup_time_and_auditable_fare():
    with TestClient(app) as client:
        places = client.get('/api/v1/tracking-demo/places').json()
        assert len(places) == 15
        form = {'pickup_id': 'guindy', 'dropoff_id': 'adyar'}
        result = client.post('/api/v1/tracking-demo/estimate', json=form).json()
        protected = client.post('/api/v1/tracking-demo/estimate', json={**form, 'handling': 'protective'}).json()
    data = road_data()
    driver = min(DRIVER_BASES, key=lambda base: (data['routes'][f'{base}:guindy']['seconds'], base))
    leg = data['routes']['guindy:adyar']
    assert result['driver']['base'] == data['places'][driver]['name']
    assert result['pickup_seconds'] == data['routes'][f'{driver}:guindy']['seconds']
    assert (result['delivery_seconds'], result['delivery_meters']) == (leg['seconds'], leg['meters'])
    assert len(result['route']['delivery']) > 2
    price = result['price']
    assert price['total'] == price['base'] + price['distance'] + price['drive_time']
    assert protected['price']['total'] - price['total'] == 149
    assert protected['loading_minutes'] > result['loading_minutes']


def test_estimate_rejects_unsupported_routes_and_extra_contact_data():
    with TestClient(app) as client:
        same = {'pickup_id': 'adyar', 'dropoff_id': 'adyar'}
        unsup = {**same, 'dropoff_id': 'bengaluru'}
        phone = {**same, 'dropoff_id': 'guindy', 'phone': '9876543210'}
        for payload in (same, unsup, phone):
            assert client.post('/api/v1/tracking-demo/estimate', json=payload).status_code == 422
        at_pickup = client.post('/api/v1/tracking-demo/estimate', json={**same, 'pickup_id': 'alandur'}).json()
        assert at_pickup['pickup_seconds'] == 0
        assert len(at_pickup['route']['approach']) == 1
