"""Traffic-aware driving estimates for trips whose driver opted in."""
from hashlib import sha256
from math import ceil, isfinite

import httpx
from redis.exceptions import RedisError

from app.core.accounts import redis_client
from app.core.config import settings


def traffic_eta(session_id, stage, origin, destination):
    if not settings.google_routes_api_key:
        return None
    key = 'cargomatch:traffic-eta:' + sha256(f'{session_id}:{stage}'.encode()).hexdigest()
    try:
        with redis_client() as redis:
            cached = redis.get(key)
            if cached is not None:
                return int(cached) if cached else None
            with redis.lock(key + ':lock', timeout=8, blocking=False):
                cached = redis.get(key)
                if cached is not None:
                    return int(cached) if cached else None
                seconds = road_duration(origin, destination)
                redis.setex(key, 45, '' if seconds is None else str(seconds))
                return seconds
    except (RedisError, ValueError):
        return None


def road_duration(origin, destination):
    points = {name: {'location': {'latLng': {'latitude': point['lat'], 'longitude': point['lng']}}}
              for name, point in [('origin', origin), ('destination', destination)]}
    try:
        reply = httpx.post('https://routes.googleapis.com/directions/v2:computeRoutes',
                           json={**points, 'travelMode': 'DRIVE', 'routingPreference': 'TRAFFIC_AWARE'},
                           headers={'X-Goog-Api-Key': settings.google_routes_api_key,
                                    'X-Goog-FieldMask': 'routes.duration,fallbackInfo'}, timeout=3)
        reply.raise_for_status()
        payload = reply.json()
        if payload.get('fallbackInfo'):
            return None
        duration = payload['routes'][0]['duration']
        seconds = float(duration[:-1]) if duration.endswith('s') else -1
        return ceil(seconds) if isfinite(seconds) and seconds >= 0 else None
    except (httpx.HTTPError, KeyError, IndexError, AttributeError, TypeError, ValueError):
        return None
