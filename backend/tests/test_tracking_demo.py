from fastapi.testclient import TestClient
import pytest

from app.api.routes.tracking_demo import DRIVER_BASES, road_data
from app.main import app


def test_estimate_uses_lowest_driver_pickup_time_and_auditable_fare():
    with TestClient(app) as client:
        places = client.get('/api/v1/tracking-demo/places').json()
        assert sum(place['city'] == 'Chennai' for place in places) == 15
        assert sum(place['city'] == 'Bengaluru' for place in places) == 6
        form = {'pickup_id': 'guindy', 'dropoff_id': 'adyar'}
        result = client.post('/api/v1/tracking-demo/estimate', json=form).json()
        protected = client.post('/api/v1/tracking-demo/estimate', json={**form, 'handling': 'protective'}).json()
    data = road_data()
    driver = min(DRIVER_BASES['Chennai'], key=lambda base: (data['routes'][f'{base}:guindy']['seconds'], base))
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


@pytest.mark.parametrize(('pickup', 'dropoff', 'origin', 'destination'), [
    ('guindy', 'electronic_city', 'Chennai', 'Bengaluru'),
    ('electronic_city', 'guindy', 'Bengaluru', 'Chennai'),
])
def test_intercity_estimate_uses_pickup_city_drivers_and_directional_road_data(pickup, dropoff, origin, destination):
    with TestClient(app) as client:
        response = client.post('/api/v1/tracking-demo/estimate', json={'pickup_id': pickup, 'dropoff_id': dropoff})
    assert response.status_code == 200
    result = response.json()
    data = road_data()
    leg = data['routes'][f'{pickup}:{dropoff}']
    assert (result['pickup']['city'], result['dropoff']['city']) == (origin, destination)
    assert result['driver']['base'] in {data['places'][driver]['name'] for driver in DRIVER_BASES[origin]}
    assert result['delivery_meters'] == leg['meters'] > 300_000
    assert result['delivery_seconds'] == leg['seconds'] > 4 * 3600
    assert result['route']['delivery'] == [{'lat': lat, 'lng': lng} for lng, lat in leg['points']]
    assert len(result['route']['delivery']) > 2
    assert result['price']['distance'] >= 5400
