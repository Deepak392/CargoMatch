"""Build ProviderFacts directly from the JSON fixtures (no database), mirroring ingestion.load's row shapes.
Used by evaluation scripts and tests so they run identically inside or outside Docker."""
import json
from datetime import date
from pathlib import Path

from app.recommendation.model import ProviderFacts


def _d(s):
    return date.fromisoformat(s)


def provider_from_record(r: dict) -> ProviderFacts:
    pid, status = r['provider_id'], r['data_status']
    cargo = tuple({'provider_id': pid, 'cargo_code': c['code'], 'supported': c['supported'], 'source_id': c['source_id'],
                   'data_status': status, 'observed_at': _d(c['observed_at'])} for c in r.get('cargo_support', []))
    caps = tuple({'id': f"{pid}:{c['code']}:{c['source_id']}", 'provider_id': pid, 'capability_code': c['code'],
                  'available': c['available'], 'valid_until': _d(c['valid_until']) if c.get('valid_until') else None,
                  'source_id': c['source_id'], 'data_status': status, 'observed_at': _d(c['observed_at'])}
                 for c in r.get('capabilities', []))
    areas = tuple({'provider_id': pid, 'area_type': a['type'], 'area_id': a['id'], 'source_id': a['source_id'],
                   'data_status': status, 'observed_at': _d(a['observed_at'])} for a in r.get('service_areas', []))
    vehicles = []
    for v in r.get('vehicles', []):
        dims = v.get('cargo_dims_cm') or [None, None, None]
        vehicles.append({'vehicle_id': v['vehicle_id'], 'provider_id': pid, 'vehicle_category': v['category'],
                         'enclosed': v['enclosed'], 'air_suspension': v['air_suspension'], 'payload_kg': v.get('payload_kg'),
                         'cargo_len_cm': dims[0], 'cargo_wid_cm': dims[1], 'cargo_hgt_cm': dims[2],
                         'source_id': v['source_id'], 'data_status': status, 'observed_at': _d(v['observed_at'])})
    routes = tuple({**route, 'route_id': route.get('route_id', f'{pid}:route:{i}'), 'cargo_code': route.get('cargo_code'),
                    'data_status': route.get('data_status', status), 'observed_at': _d(route['observed_at'])}
                   for i, route in enumerate(r.get('routes', []), 1))
    return ProviderFacts(pid, r['name'], r['record_status'], status, r.get('base_locality'), cargo, caps, areas,
                         tuple(vehicles), routes)


def load(root: Path, mode: str = 'real'):
    """Returns (providers, locality_zone, reference)."""
    ref = json.loads((root / 'reference/taxonomy.json').read_text(encoding='utf-8'))
    if mode != 'real':
        raise ValueError('Only real provider records are available.')
    folder = root / 'processed' / 'providers'
    providers = [provider_from_record(json.loads(p.read_text(encoding='utf-8'))) for p in sorted(folder.glob('*.json'))]
    return providers, {loc['locality_id']: loc['zone_id'] for loc in ref['locality']}, ref


def chunks(root: Path, mode: str = 'real') -> list[dict]:
    """Passages exactly as the indexer would create them (no embeddings)."""
    from app.retrieval.chunking import chunk_document
    if mode != 'real':
        raise ValueError('Only real provider records are available.')
    folder = root / 'processed' / 'providers'
    out = []
    for p in sorted(folder.glob('*.json')):
        r = json.loads(p.read_text(encoding='utf-8'))
        for d in r.get('documents', []):
            out += chunk_document({**d, 'provider_id': r['provider_id'], 'data_status': r['data_status']})
    return out


def graph_equivalent(root: Path, mode: str = 'real') -> dict:
    from app.graph.signals import corroboration_from_chunks
    return corroboration_from_chunks(chunks(root, mode))
