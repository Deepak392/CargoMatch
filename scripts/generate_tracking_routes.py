"""Generate the Chennai estimator data using the project's local OSRM graph."""

import argparse
import json
from itertools import permutations
from math import ceil
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

PLACES = {
    'adyar': ('Adyar', 13.006295, 80.257423),
    'alandur': ('Alandur', 13.004293, 80.201134),
    'anna_nagar': ('Anna Nagar', 13.0850, 80.2101),
    'egmore': ('Egmore', 13.0780, 80.2609),
    'guindy': ('Guindy', 13.008041, 80.213141),
    'koyambedu': ('Koyambedu', 13.0694, 80.2022),
    'mylapore': ('Mylapore', 13.0335, 80.2698),
    'nungambakkam': ('Nungambakkam', 13.0629, 80.2395),
    'perungudi': ('Perungudi', 12.9605, 80.2443),
    'porur': ('Porur', 13.0353, 80.1560),
    'tambaram': ('Tambaram', 12.9249, 80.1000),
    't_nagar': ('T Nagar', 13.0417, 80.2337),
    'taramani': ('Taramani', 12.9862, 80.2430),
    'thiruvanmiyur': ('Thiruvanmiyur', 12.9853, 80.2594),
    'velachery': ('Velachery', 12.9767, 80.2207),
}


def request(base_url, service, coordinates, **options):
    points = ';'.join(f'{lon:.6f},{lat:.6f}' for lon, lat in coordinates)
    url = f'{base_url.rstrip("/")}/{service}/v1/driving/{points}?{urlencode(options)}'
    with urlopen(url, timeout=15) as response:
        result = json.load(response)
    if result['code'] != 'Ok' or any(point['distance'] > 100 for point in result['waypoints']):
        raise ValueError(f'OSRM did not find nearby road points for {points}')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--osrm-url', default='http://127.0.0.1:15050')
    parser.add_argument('--output', type=Path, default=Path('data/reference/tracking-demo-routes.json'))
    args = parser.parse_args()
    places = {}
    for key, (name, lat, lon) in PLACES.items():
        location = request(args.osrm_url, 'nearest', [(lon, lat)], number=1)['waypoints'][0]['location']
        places[key] = {'name': name, 'point': location}
    routes = {}
    for origin, destination in permutations(places, 2):
        result = request(args.osrm_url, 'route', [places[origin]['point'], places[destination]['point']],
                         overview='simplified', geometries='geojson')['routes'][0]
        routes[f'{origin}:{destination}'] = {
            'seconds': ceil(result['duration']), 'meters': round(result['distance']),
            'points': result['geometry']['coordinates'],
        }
    with args.output.open('w', encoding='utf-8', newline='\n') as output:
        output.write('{\n  "source": "Chennai OSRM road graph, OpenStreetMap contributors",\n')
        output.write(f'  "places": {json.dumps(places, separators=(",", ":"))},\n  "routes": {{\n')
        output.write(',\n'.join(f'    {json.dumps(key)}: {json.dumps(route, separators=(",", ":"))}'
                                for key, route in routes.items()))
        output.write('\n  }\n}\n')
    print(f'Generated {len(routes)} directed routes across {len(places)} Chennai locations')


if __name__ == '__main__':
    main()
