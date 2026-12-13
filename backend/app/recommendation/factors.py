"""Soft ranking factors for ELIGIBLE providers, each in [0, 1] or None when unavailable."""
from app.recommendation import config
from app.recommendation.eligibility import area_covers, check_intercity_route, is_fresh, vehicle_fit
from app.recommendation.model import NO, UNKNOWN, YES, Context, ProviderFacts, Shipment


def _status_weight(rows, key, ctx):
    fresh_yes = [r for r in rows if r[key] == YES and is_fresh(r, ctx)]
    return max((config.STATUS_WEIGHT.get(r['data_status'], 0.0) for r in fresh_yes), default=0.0)


def capability_fit(p: ProviderFacts, s: Shipment, ctx: Context):
    """Mean evidence strength over required + preferred capabilities. Nothing requested -> 1.0 (neutral)."""
    codes = list(s.required_capabilities) + [c for c in s.preferred_capabilities if c not in s.required_capabilities]
    if not codes:
        return 1.0, {'requested': []}
    values = {c: _status_weight([r for r in p.capabilities if r['capability_code'] == c], 'available', ctx)
              for c in codes}
    return sum(values.values()) / len(codes), {'per_capability': values,
                                                'preferred_matched': [c for c in s.preferred_capabilities if values[c] > 0]}


def _soft(v):
    return {YES: 1.0, UNKNOWN: config.UNKNOWN_SOFT_VALUE, NO: 0.0}[v]


def vehicle_suitability(p: ProviderFacts, s: Shipment, ctx: Context):
    """Best fitting vehicle: enclosure (always a soft preference for IT equipment) and, when shock protection is
    requested, air suspension. Category-level labels are never treated as facts."""
    shock = 'SHOCK_PROTECTION' in s.required_capabilities + s.preferred_capabilities
    best, best_id = None, None
    for v in sorted(p.vehicles, key=lambda v: v['vehicle_id']):
        if not is_fresh(v, ctx) or vehicle_fit(v, s) != YES:
            continue
        parts = [_soft(v['enclosed'])] + ([_soft(v['air_suspension'])] if shock else [])
        score = sum(parts) / len(parts)
        if best is None or score > best:
            best, best_id = score, v['vehicle_id']
    return (best if best is not None else 0.0), {'vehicle_id': best_id}


def geographic_fit(p: ProviderFacts, s: Shipment, ctx: Context):
    """Coverage specificity of pickup and delivery; plus whether the provider's base is in the pickup zone.
    No distances: locality coordinates are not sourced yet, so no proximity is computed."""
    pair = ctx.intercity_pair(s)
    if pair:
        route = check_intercity_route(p, s.cargo_category, pair, ctx)
        return float(route.result == YES), {'route_refs': route.fact_refs}
    levels = [area_covers(p, loc, ctx)[1] for loc in (s.pickup_locality_id, s.destination_locality_id)]
    coverage = sum(config.LOCALITY_COVERAGE if lvl == 'locality' else config.ZONE_COVERAGE if lvl == 'zone' else 0.0
                   for lvl in levels) / 2
    base_zone = ctx.locality_zone.get(p.base_locality_id) if p.base_locality_id else None
    same_zone = 1.0 if base_zone and base_zone == ctx.locality_zone.get(s.pickup_locality_id) else 0.0
    return 0.5 * coverage + 0.5 * same_zone, {'coverage_levels': levels, 'base_in_pickup_zone': bool(same_zone),
                                             'distance': 'not computed (no sourced coordinates)'}


def cargo_compatibility(p: ProviderFacts, s: Shipment, ctx: Context):
    rows = [r for r in p.cargo if r['cargo_code'] == s.cargo_category]
    return _status_weight(rows, 'supported', ctx), {}


def graph_corroboration(p: ProviderFacts, s: Shipment, ctx: Context):
    """Share of requested capabilities (required + preferred) that a document passage DESCRIBES in the graph.
    With no handling requested: 1.0 if a passage MENTIONS the cargo class, else 0.0. None if the graph is down."""
    if ctx.graph is None:
        return None, {'status': 'graph unavailable'}
    g = ctx.graph.get(p.provider_id, {'capabilities': {}, 'cargo': {}})
    requested = sorted(set(s.required_capabilities) | set(s.preferred_capabilities))
    if requested:
        hit = {c: g['capabilities'][c] for c in requested if c in g['capabilities']}
        return len(hit) / len(requested), {'corroborated': hit, 'requested': requested}
    chunks = g['cargo'].get(s.cargo_category, [])
    return (1.0 if chunks else 0.0), {'corroborated': {s.cargo_category: chunks} if chunks else {}}


FACTORS = {
    'capability_fit': capability_fit,
    'vehicle_suitability': vehicle_suitability,
    'geographic_fit': geographic_fit,
    'cargo_compatibility': cargo_compatibility,
    'graph_corroboration': graph_corroboration,
}
