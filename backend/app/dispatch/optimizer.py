"""Shortlist driver/vehicle pairs and solve an exact, one-job-per-driver assignment."""
from dataclasses import dataclass
from datetime import timedelta
from math import asin, ceil, cos, isfinite, radians, sin, sqrt

import httpx
import numpy as np
from scipy.optimize import linear_sum_assignment

from app.recommendation.eligibility import ENCLOSED, vehicle_fit
from app.recommendation.model import YES

RADIUS_KM = 25
MAX_ROAD_SNAP_METERS = 500
LOCATION_TTL = timedelta(minutes=10)
LOOKAHEAD = timedelta(minutes=30)


class RoutingUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Candidate:
    driver_id: str
    reference: str
    pickup_seconds: int
    pickup_meters: int
    delivery_seconds: int
    pickup_at: str
    delivery_at: str


def nearby(a, b):
    lat_a, lon_a = map(radians, a)
    lat_b, lon_b = map(radians, b)
    hav = sin((lat_b - lat_a) / 2)**2 + cos(lat_a) * cos(lat_b) * sin((lon_b - lon_a) / 2)**2
    return 6371 * 2 * asin(sqrt(min(1, hav))) <= RADIUS_KM


def compatible(driver, job, shipment, now):
    return (
        driver['provider_id'] == job['provider_id']
        and driver['opted_in'] and driver['available']
        and timedelta(0) <= now - driver['location_at'] <= LOCATION_TTL
        and driver['available_until'] > now
        and job['pickup_from'] <= now + LOOKAHEAD and job['pickup_by'] > now
        and set(shipment.required_capabilities).issubset(driver['capabilities'])
        and (ENCLOSED not in shipment.required_capabilities or driver['enclosed'] == YES)
        and vehicle_fit(driver, shipment) == YES
        and nearby((driver['lat'], driver['lon']), (job['pickup_lat'], job['pickup_lon']))
    )


def schedule(driver, job, now, pickup_seconds, delivery_seconds):
    pickup_at = max(now + timedelta(seconds=pickup_seconds), job['pickup_from'])
    departure = pickup_at + timedelta(minutes=job['loading_minutes'])
    delivery_at = max(departure + timedelta(seconds=delivery_seconds), job['delivery_from'])
    finish = delivery_at + timedelta(minutes=job['unloading_minutes'])
    if pickup_at > job['pickup_by'] or finish > min(driver['available_until'], job['delivery_by']):
        return None
    return pickup_at.isoformat(), delivery_at.isoformat()


def route_matrix(base_url, coordinates, sources, destinations):
    if not base_url:
        raise RoutingUnavailable('Set a road routing service before running dispatch.')
    path = ';'.join(f'{lon:.6f},{lat:.6f}' for lat, lon in coordinates)
    try:
        response = httpx.get(f'{base_url.rstrip("/")}/table/v1/driving/{path}', params={
            'annotations': 'duration,distance',
            'sources': ';'.join(map(str, sources)),
            'destinations': ';'.join(map(str, destinations)),
        }, timeout=5)
        response.raise_for_status()
        data = response.json()
        durations, distances = data['durations'], data['distances']
        if data.get('code') != 'Ok' or any(
            len(matrix) != len(sources) or any(len(row) != len(destinations) for row in matrix)
            for matrix in (durations, distances)
        ):
            raise ValueError('Invalid matrix shape')
        def close_to_road(waypoints, count):
            if len(waypoints) != count:
                raise ValueError('Invalid waypoint count')
            return [isinstance(point, dict) and isinstance(point.get('distance'), (int, float))
                    and 0 <= point['distance'] <= MAX_ROAD_SNAP_METERS for point in waypoints]

        valid_sources = close_to_road(data['sources'], len(sources))
        valid_destinations = close_to_road(data['destinations'], len(destinations))
        # Ignore only the affected legs when a point was snapped far from the road graph.
        return tuple([[value if valid_sources[i] and valid_destinations[j] else None for j, value in enumerate(row)]
                      for i, row in enumerate(matrix)] for matrix in (durations, distances))
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise RoutingUnavailable('The road routing service could not return a valid driving matrix.') from exc


def candidates(base_url, drivers, jobs, shipments, now, declined=frozenset()):
    pairs = [(i, j) for i, driver in enumerate(drivers) for j, job in enumerate(jobs)
             if (driver['driver_id'], job['reference']) not in declined
             and compatible(driver, job, shipments[job['reference']], now)]
    if not pairs:
        return []
    driver_indices, job_indices = (sorted({pair[n] for pair in pairs}) for n in (0, 1))
    drivers_in_matrix = {i: n for n, i in enumerate(driver_indices)}
    jobs_in_matrix = {j: n for n, j in enumerate(job_indices)}
    coordinates = [(drivers[i]['lat'], drivers[i]['lon']) for i in driver_indices]
    pickup_offset = len(coordinates)
    coordinates += [(jobs[j]['pickup_lat'], jobs[j]['pickup_lon']) for j in job_indices]
    delivery_offset = len(coordinates)
    coordinates += [(jobs[j]['delivery_lat'], jobs[j]['delivery_lon']) for j in job_indices]
    durations, distances = route_matrix(base_url, coordinates, range(delivery_offset), range(pickup_offset, len(coordinates)))
    result = []
    for i, j in pairs:
        source, pickup = drivers_in_matrix[i], jobs_in_matrix[j]
        pickup_time, pickup_distance = durations[source][pickup], distances[source][pickup]
        delivery_time = durations[pickup_offset + pickup][len(job_indices) + pickup]
        if any(not isinstance(x, (float, int)) or not isfinite(x) or x < 0
               for x in (pickup_time, pickup_distance, delivery_time)):
            continue
        pickup_time, delivery_time = ceil(pickup_time), ceil(delivery_time)
        times = schedule(drivers[i], jobs[j], now, pickup_time, delivery_time)
        if times:
            result.append(Candidate(drivers[i]['driver_id'], jobs[j]['reference'], pickup_time,
                                    ceil(pickup_distance), delivery_time, *times))
    return result


def optimize(edges):
    """Maximize the number of matches, then minimize total driving time to pickup."""
    if not edges:
        return []
    requests = sorted({edge.reference for edge in edges})
    drivers = sorted({edge.driver_id for edge in edges})
    request_index = {reference: i for i, reference in enumerate(requests)}
    driver_index = {driver: i for i, driver in enumerate(drivers)}
    by_cell = {(request_index[e.reference], driver_index[e.driver_id]): e for e in edges}
    unassigned = len(requests) * max(e.pickup_seconds for e in edges) + 1
    costs = np.full((len(requests), len(drivers) + len(requests)), unassigned + 1, dtype=np.int64)
    costs[:, len(drivers):] = unassigned
    for cell, edge in by_cell.items():
        costs[cell] = edge.pickup_seconds
    rows, columns = linear_sum_assignment(costs)
    return [by_cell[(i, j)] for i, j in zip(rows, columns) if (i, j) in by_cell]


def greedy(edges, requests):
    remaining = set(e.driver_id for e in edges)
    by_request = {}
    for edge in edges:
        by_request.setdefault(edge.reference, []).append(edge)
    matches = []
    for reference in requests:
        feasible = [e for e in by_request.get(reference, ()) if e.driver_id in remaining]
        if feasible:
            edge = min(feasible, key=lambda e: (e.pickup_seconds, e.driver_id))
            remaining.remove(edge.driver_id)
            matches.append(edge)
    return matches
