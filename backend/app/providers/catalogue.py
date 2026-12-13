"""Public provider directory queries for documented city-to-city routes."""

from sqlalchemy import select

from app.db import data_models as m


def route_details(conn, provider_ids, origin=None, destination=None, *, public_only=False):
    route = m.provider_route
    source = m.metadata.tables['data_source']
    origin_city, destination_city = m.city.alias('origin_city'), m.city.alias('destination_city')
    query = select(route, source.c.title.label('source_title'), source.c.url.label('source_url'),
                   origin_city.c.name.label('origin_name'), destination_city.c.name.label('destination_name')).join(
        source, source.c.source_id == route.c.source_id
    ).join(origin_city, origin_city.c.city_id == route.c.origin_city_id
    ).join(destination_city, destination_city.c.city_id == route.c.destination_city_id
    ).where(route.c.provider_id.in_(provider_ids))
    if origin is not None and destination is not None:
        query = query.where(route.c.origin_city_id == origin, route.c.destination_city_id == destination)
    if public_only:
        query = query.where(route.c.data_status == 'source_listed', source.c.source_type == 'provider_website')
    return [dict(row) for row in conn.execute(query.order_by(
        route.c.origin_city_id, route.c.destination_city_id, route.c.route_id
    )).mappings()]


def list_providers(conn, limit=50, offset=0, origin=None, destination=None):
    provider = m.provider
    cols = [provider.c[key] for key in ('provider_id', 'name', 'description', 'record_status',
                                       'data_status', 'base_locality_id', 'last_updated_at')]
    query = select(*cols).where(m.listed_provider())
    if origin is not None and destination is not None:
        route = m.provider_route
        query = query.where(select(route.c.route_id).where(
            route.c.provider_id == provider.c.provider_id,
            route.c.origin_city_id == origin, route.c.destination_city_id == destination,
        ).exists())
    rows = [dict(row) for row in conn.execute(query.order_by(provider.c.provider_id).limit(limit).offset(offset)).mappings()]
    by_provider = {}
    for route in route_details(conn, [row['provider_id'] for row in rows], origin, destination):
        by_provider.setdefault(route['provider_id'], []).append(route)
    for row in rows:
        row['routes'] = by_provider.get(row['provider_id'], [])
    return rows
