"""Road-based estimates from simulated drivers near each pickup city."""

import json
import os
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from app.dispatch.optimizer import Candidate, optimize

router = APIRouter(prefix='/api/v1/tracking-demo', tags=['tracking-demo'])
DRIVER_BASES = {
    'Chennai': ('alandur', 'anna_nagar', 'mylapore', 'velachery'),
    'Bengaluru': ('electronic_city', 'jayanagar', 'whitefield', 'yeshwanthpur'),
}
BASE_FARE = 199
PER_KM = 18
PER_DRIVING_MINUTE = 2
PROTECTIVE_HANDLING_FEE = 149


class EstimateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    pickup_id: str
    dropoff_id: str
    handling: Literal['standard', 'protective'] = 'standard'


@lru_cache(maxsize=1)
def road_data():
    reference = Path(os.getenv('CARGOMATCH_DATA_ROOT', '/app/data')) / 'reference'
    places_by_id, routes = {}, {}
    for city, filename in (('Chennai', 'tracking-demo-routes.json'),
                           ('Bengaluru', 'tracking-demo-intercity-routes.json')):
        data = json.loads((reference / filename).read_text(encoding='utf-8'))
        places_by_id.update({key: {**place, 'city': city} for key, place in data['places'].items()})
        routes.update(data['routes'])
    return {'places': places_by_id, 'routes': routes}


def point(coordinates):
    longitude, latitude = coordinates
    return {'lat': latitude, 'lng': longitude}


@router.get('/places')
def places():
    return [{'id': key, 'name': place['name'], 'city': place['city']} for key, place in road_data()['places'].items()]


@router.post('/estimate')
def estimate(request: EstimateRequest):
    data = road_data()
    places_by_id, routes = data['places'], data['routes']
    pickup, dropoff = request.pickup_id, request.dropoff_id
    delivery = routes.get(f'{pickup}:{dropoff}')
    if pickup not in places_by_id or dropoff not in places_by_id or pickup == dropoff:
        raise HTTPException(422, detail={'code': 'INVALID_DEMO_ROUTE',
                                         'message': 'Choose two different locations from the list.'})
    if delivery is None:
        raise HTTPException(422, detail={'code': 'INVALID_DEMO_ROUTE',
                                         'message': 'There is no demo road route for these locations.'})

    pickup_place, dropoff_place = places_by_id[pickup], places_by_id[dropoff]
    loading_minutes = 10 if request.handling == 'protective' else 5
    now = datetime.now(timezone.utc)
    approaches = {}
    candidates = []
    for driver_base in DRIVER_BASES[pickup_place['city']]:
        approach = (routes[f'{driver_base}:{pickup}'] if driver_base != pickup else
                    {'seconds': 0, 'meters': 0, 'points': [places_by_id[pickup]['point']]})
        approaches[driver_base] = approach
        pickup_at = now + timedelta(seconds=approach['seconds'])
        dropoff_at = pickup_at + timedelta(minutes=loading_minutes, seconds=delivery['seconds'])
        candidates.append(Candidate(driver_base, 'demo-shipment', approach['seconds'], approach['meters'],
                                    delivery['seconds'], pickup_at.isoformat(), dropoff_at.isoformat()))
    match, = optimize(candidates)
    approach = approaches[match.driver_id]

    price = {
        'base': BASE_FARE,
        'distance': (delivery['meters'] * PER_KM + 500) // 1000,
        'drive_time': (delivery['seconds'] * PER_DRIVING_MINUTE + 30) // 60,
        'protective_handling': PROTECTIVE_HANDLING_FEE if request.handling == 'protective' else 0,
    }
    return {
        'pickup': {**pickup_place, 'point': point(pickup_place['point'])},
        'dropoff': {**dropoff_place, 'point': point(dropoff_place['point'])},
        'driver': {'base': places_by_id[match.driver_id]['name'], 'point': point(places_by_id[match.driver_id]['point']),
                   'candidate_count': len(candidates)},
        'route': {'approach': [point(p) for p in approach['points']],
                  'delivery': [point(p) for p in delivery['points']]},
        'pickup_seconds': match.pickup_seconds,
        'delivery_seconds': delivery['seconds'],
        'loading_minutes': loading_minutes,
        'delivery_meters': delivery['meters'],
        'price': {**price, 'total': sum(price.values()), 'per_km': PER_KM, 'per_driving_minute': PER_DRIVING_MINUTE},
    }
