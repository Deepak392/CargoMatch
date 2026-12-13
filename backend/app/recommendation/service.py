"""Loads provider facts from PostgreSQL and runs the pure ranking function."""
import json
import logging
import time
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select

from app.db import data_models as m
from app.db.recommendation_models import recommendation_run
from app.db.shipment_models import shipment as shipment_table
from app.recommendation.model import Context, ProviderFacts, Shipment
from app.recommendation.ranking import rank


log = logging.getLogger('cargomatch')


class ShipmentNotFound(Exception):
    pass


def load_providers(conn, mode: str) -> list[ProviderFacts]:
    t = m.provider
    if mode != 'real':
        raise ValueError('Only real providers can be recommended.')
    rows = conn.execute(select(t).where(m.listed_provider())).mappings().all()
    ids = [r['provider_id'] for r in rows]
    by = {}
    for name, table in (('cargo', m.cargo), ('capabilities', m.capability), ('areas', m.area), ('vehicles', m.vehicle),
                        ('routes', m.provider_route)):
        for r in conn.execute(select(table).where(table.c.provider_id.in_(ids))).mappings():
            by.setdefault((r['provider_id'], name), []).append(dict(r))
    return [ProviderFacts(r['provider_id'], r['name'], r['record_status'], r['data_status'], r['base_locality_id'],
                          **{k: tuple(by.get((r['provider_id'], k), ())) for k in ('cargo', 'capabilities', 'areas', 'vehicles', 'routes')})
            for r in rows]


def locality_zones(conn) -> dict:
    return {r['locality_id']: r['zone_id'] for r in conn.execute(select(m.locality.c.locality_id, m.locality.c.zone_id)).mappings()}


def load_shipment(conn, shipment_id: str) -> Shipment:
    row = conn.execute(select(shipment_table).where(shipment_table.c.shipment_id == shipment_id)).mappings().first()
    if row is None:
        raise ShipmentNotFound(shipment_id)
    return Shipment.from_snapshot(shipment_id, row['result']['shipment'])


def graph_signal(provider_ids):
    """Corroboration from Neo4j, or None if the graph is unreachable (ranking then reports it as degraded)."""
    try:
        from app.graph.client import driver
        from app.graph.signals import corroboration_from_graph
        with driver() as d:
            return corroboration_from_graph(d, provider_ids)
    except Exception as exc:  # noqa: BLE001 - any graph failure degrades this one factor, never the request
        log.warning(json.dumps({'event': 'graph_signal_unavailable', 'error': type(exc).__name__}))
        return None


def recommend(engine, shipment_id: str, strategy: str = 'HYBRID', mode: str = 'real', as_of=None,
              graph_loader=graph_signal) -> dict:
    timings = {}
    t0 = time.perf_counter()
    with engine.connect() as conn:
        s = load_shipment(conn, shipment_id)
        providers = load_providers(conn, mode)
        zones = locality_zones(conn)
        locality_city = dict(conn.execute(select(m.locality.c.locality_id, m.locality.c.city_id)).all())
        city_names = dict(conn.execute(select(m.city.c.city_id, m.city.c.name)).all())
    timings['load_ms'] = round((time.perf_counter() - t0) * 1000, 2)
    tg = time.perf_counter()
    active = [p.provider_id for p in providers if p.record_status == 'active']
    graph = graph_loader(active) if strategy == 'HYBRID' and active else None
    timings['graph_ms'] = round((time.perf_counter() - tg) * 1000, 2)
    ctx = Context(as_of=as_of or datetime.now(timezone.utc).date(), locality_zone=zones, graph=graph,
                  locality_city=locality_city)
    t1 = time.perf_counter()
    result = rank(providers, s, ctx, strategy)
    pair = ctx.intercity_pair(s)
    if pair:
        result['intercity_route'] = {'origin_city_id': pair[0], 'destination_city_id': pair[1],
                                     'origin_name': city_names[pair[0]], 'destination_name': city_names[pair[1]]}
    timings['rank_ms'] = round((time.perf_counter() - t1) * 1000, 2)
    run = {'run_id': str(uuid4()), 'shipment_id': shipment_id, 'mode': mode,
           'created_at': datetime.now(timezone.utc), **result, 'latency_ms': timings}
    with engine.begin() as conn:
        conn.execute(recommendation_run.insert().values(
            run_id=run['run_id'], shipment_id=shipment_id, created_at=run['created_at'], strategy=strategy,
            config_version=result['config_version'], mode=mode, as_of=ctx.as_of,
            result={k: v for k, v in run.items() if k not in ('created_at',)}, latency_ms=timings))
    return run
