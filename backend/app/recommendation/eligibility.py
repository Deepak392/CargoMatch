"""Hard eligibility (NFR-AI-07, BR-02). Unknown or stale evidence never establishes eligibility.

Outcome per provider:
  EXCLUDED    - at least one hard check has a known failure
  UNCONFIRMED - no known failure, but at least one hard check is unknown (shown unranked)
  ELIGIBLE    - every hard check is satisfied by fresh positive evidence
"""
from datetime import date, datetime

from app.recommendation.model import NO, UNKNOWN, YES, Check, Context, ProviderFacts, Shipment, tri_and, tri_or

ENCLOSED = 'ENCLOSED_TRANSPORT'


def _day(v):
    return v.date() if isinstance(v, datetime) else v


def is_fresh(row, ctx: Context) -> bool:
    if (ctx.as_of - _day(row['observed_at'])).days > ctx.stale_after_days:
        return False
    valid_until = row.get('valid_until')
    return not (valid_until is not None and ctx.as_of > _day(valid_until))


def fact_value(rows, key, ctx):
    """Combine facts from one or more sources: fresh yes+no conflict -> unknown."""
    fresh = {r[key] for r in rows if is_fresh(r, ctx)}
    if YES in fresh and NO in fresh:
        return UNKNOWN, 'CONFLICT'
    if YES in fresh:
        return YES, None
    if NO in fresh:
        return NO, None
    stale_known = any(not is_fresh(r, ctx) and r[key] in (YES, NO) for r in rows)
    return UNKNOWN, 'STALE' if stale_known else None


def check_cargo(p: ProviderFacts, s: Shipment, ctx) -> Check:
    rows = [r for r in p.cargo if r['cargo_code'] == s.cargo_category]
    value, note = fact_value(rows, 'supported', ctx)
    refs = [f"{p.provider_id}:cargo:{s.cargo_category}"] if rows else []
    if value == YES:
        return Check('cargo', YES, fact_refs=refs)
    if value == NO:
        return Check('cargo', NO, 'CARGO_UNSUPPORTED', refs)
    return Check('cargo', UNKNOWN, f'CARGO_{note}' if note else 'CARGO_UNDOCUMENTED', refs)


def check_capability(p: ProviderFacts, code: str, ctx) -> Check:
    rows = [r for r in p.capabilities if r['capability_code'] == code]
    value, note = fact_value(rows, 'available', ctx)
    refs = [r['id'] for r in rows]
    if value == YES:
        return Check(f'capability:{code}', YES, fact_refs=refs)
    if value == NO:
        return Check(f'capability:{code}', NO, f'CAPABILITY_MISSING:{code}', refs)
    reason = {'CONFLICT': 'CAPABILITY_CONFLICT', 'STALE': 'CAPABILITY_STALE'}.get(note, 'CAPABILITY_UNDOCUMENTED')
    return Check(f'capability:{code}', UNKNOWN, f'{reason}:{code}', refs)


def area_covers(p: ProviderFacts, locality_id: str, ctx):
    """yes if a fresh area row covers the locality (directly or via its zone); level = 'locality'|'zone'."""
    zone = ctx.locality_zone.get(locality_id)
    fresh = [a for a in p.areas if is_fresh(a, ctx)]
    for level, rows in (('locality', [a for a in fresh if a['area_type'] == 'locality' and a['area_id'] == locality_id]),
                        ('zone', [a for a in fresh if a['area_type'] == 'zone' and a['area_id'] == zone])):
        if rows:
            return YES, level, [f"{p.provider_id}:area:{r['area_type']}:{r['area_id']}" for r in rows]
    if not fresh or all(a['data_status'] == 'source_listed' for a in fresh):
        return UNKNOWN, None, []  # Public pages may list example service areas.
    return NO, None, []


def check_area(p: ProviderFacts, s: Shipment, ctx) -> Check:
    results = [area_covers(p, loc, ctx) for loc in (s.pickup_locality_id, s.destination_locality_id)]
    value = tri_and(r[0] for r in results)
    refs = [ref for r in results for ref in r[2]]
    if value == YES:
        return Check('service_area', YES, fact_refs=refs)
    if value == NO:
        return Check('service_area', NO, 'AREA_NOT_SERVED', refs)
    stale = any(not is_fresh(a, ctx) for a in p.areas)
    reason = 'AREA_PARTIALLY_DOCUMENTED' if refs else 'AREA_STALE' if stale else 'AREA_UNDOCUMENTED'
    return Check('service_area', UNKNOWN, reason, refs)


def vehicle_fit(v: dict, s: Shipment) -> str:
    """Capacity check for one vehicle. Unknown specs -> unknown. Approximation: one packed size per item,
    upright fit when required, and total volume as a necessary (not sufficient) loading condition."""
    parts = []
    parts.append(UNKNOWN if v.get('payload_kg') is None else YES if v['payload_kg'] >= s.total_weight_kg else NO)
    dims = [v.get('cargo_len_cm'), v.get('cargo_wid_cm'), v.get('cargo_hgt_cm')]
    if any(d is None for d in dims):
        parts.append(UNKNOWN)
    else:
        if 'UPRIGHT_TRANSPORT' in s.required_capabilities:
            # Keep the packed height vertical while allowing the footprint to turn.
            item = sorted(s.dimensions_cm[:2]) + [s.dimensions_cm[2]]
            space = sorted(dims[:2]) + [dims[2]]
        else:
            item, space = sorted(s.dimensions_cm), sorted(dims)
        parts.append(YES if all(i <= c for i, c in zip(item, space)) else NO)
        item_vol = s.dimensions_cm[0] * s.dimensions_cm[1] * s.dimensions_cm[2]
        parts.append(YES if s.quantity * item_vol <= dims[0] * dims[1] * dims[2] else NO)
    return tri_and(parts)


def check_vehicles(p: ProviderFacts, s: Shipment, ctx) -> Check:
    """At least one fresh vehicle must fit. If enclosed transport is required, that same vehicle must be
    enclosed='yes': a provider-level ENCLOSED_TRANSPORT claim cannot override its vehicle records."""
    need_enclosed = ENCLOSED in s.required_capabilities
    per_vehicle = []
    for v in p.vehicles:
        if not is_fresh(v, ctx):
            per_vehicle.append((v['vehicle_id'], UNKNOWN))
            continue
        parts = [vehicle_fit(v, s)] + ([v['enclosed']] if need_enclosed else [])
        per_vehicle.append((v['vehicle_id'], tri_and(parts)))
    value = tri_or(r for _, r in per_vehicle)
    refs = [vid for vid, r in per_vehicle if r == YES] or [vid for vid, _ in per_vehicle]
    if value == YES:
        return Check('vehicle', YES, fact_refs=refs)
    if value == NO:
        if need_enclosed and all(v['enclosed'] == NO for v in p.vehicles):
            return Check('vehicle', NO, 'ENCLOSED_VEHICLE_UNAVAILABLE', refs)
        return Check('vehicle', NO, 'VEHICLE_TOO_SMALL', refs)
    return Check('vehicle', UNKNOWN, 'VEHICLE_UNDOCUMENTED' if not p.vehicles else 'VEHICLE_SPEC_UNKNOWN', refs)


def check_intercity_route(p: ProviderFacts, cargo, pair, ctx):
    routes = [r for r in p.routes if (r['origin_city_id'], r['destination_city_id']) == pair
              and r['data_status'] in ('source_listed', 'provider_supplied') and is_fresh(r, ctx)]
    exact = [r['route_id'] for r in routes if r['cargo_code'] == cargo]
    generic = [r['route_id'] for r in routes if r['cargo_code'] is None]
    if exact:
        return Check('intercity_route', YES, fact_refs=exact)
    reason = 'INTERCITY_CARGO_UNDOCUMENTED' if generic else 'INTERCITY_ROUTE_UNDOCUMENTED'
    return Check('intercity_route', UNKNOWN, reason, generic)


def evaluate(p: ProviderFacts, s: Shipment, ctx: Context):
    """Returns (outcome, checks)."""
    if p.record_status != 'active':
        reason = 'PROVIDER_PENDING_REVIEW' if p.record_status == 'pending_review' else 'PROVIDER_INACTIVE'
        return 'EXCLUDED', [Check('record_status', NO, reason)]
    pair = ctx.intercity_pair(s)
    coverage = check_intercity_route(p, s.cargo_category, pair, ctx) if pair else check_area(p, s, ctx)
    checks = [check_cargo(p, s, ctx), coverage]
    checks += [check_capability(p, c, ctx) for c in s.required_capabilities]
    checks.append(check_vehicles(p, s, ctx))
    overall = tri_and(c.result for c in checks)
    return {YES: 'ELIGIBLE', NO: 'EXCLUDED', UNKNOWN: 'UNCONFIRMED'}[overall], checks


def as_date(value) -> date:
    return value if isinstance(value, date) and not isinstance(value, datetime) else _day(value)
