"""Phase 4 tests: eligibility, vehicle-level enclosure, ranking determinism, baselines, metrics.
Pure functions only (no database); the live API is covered in test_data_integration.py."""
import ast
import itertools
import json
import random
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from app.evaluation.ranking_metrics import hit_at_k, ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank, summarise
from app.recommendation import config
from app.recommendation.eligibility import evaluate, is_fresh, vehicle_fit
from app.recommendation.model import Context, ProviderFacts, Shipment, tri_and, tri_or
from app.recommendation.offline import load
from app.recommendation.ranking import rank

ROOT = Path(__file__).resolve().parents[2] / 'data'
if not ROOT.exists():
    ROOT = Path('/app/data')
_, ZONES, REF = load(ROOT)
AS_OF = date(2026, 12, 1)
CTX = Context(AS_OF, ZONES)
TODAY = '2026-11-28'


def ship(**kw):
    base = dict(shipment_id='S', cargo_category='SERVER', quantity=2, total_weight_kg=40.0, dimensions_cm=(40.0, 40.0, 50.0),
                pickup_locality_id='guindy', destination_locality_id='adyar')
    base.update(kw)
    return Shipment(**base)


def fact(**kw):
    return {'source_id': 'SRC-SYN-001', 'data_status': 'synthetic', 'observed_at': date.fromisoformat(TODAY), **kw}


def provider(pid='PRV-S-9001', status='active', cargo='yes', caps=None, areas=(('zone', 'south'),), vehicles=None, base='guindy'):
    caps = caps or {}
    vehicles = vehicles if vehicles is not None else [dict(enclosed='yes', air_suspension='yes', payload_kg=1000,
                                                           cargo_len_cm=200, cargo_wid_cm=150, cargo_hgt_cm=150)]
    return ProviderFacts(
        pid, 'Synthetic Test', status, 'synthetic', base,
        cargo=(fact(provider_id=pid, cargo_code='SERVER', supported=cargo),) if cargo else (),
        capabilities=tuple(fact(id=f'{pid}:{c}:{i}', provider_id=pid, capability_code=c, available=v, valid_until=None,
                                **({'observed_at': date(2025, 1, 1)} if 'stale' in c.lower() else {}))
                           for i, (c, v) in enumerate(caps.items())),
        areas=tuple(fact(provider_id=pid, area_type=t, area_id=a) for t, a in areas),
        vehicles=tuple(fact(vehicle_id=f'VEH-{pid[4:]}-{i:02d}', provider_id=pid, vehicle_category='LCV_CLOSED', **v)
                       for i, v in enumerate(vehicles, start=1)))


PROVIDERS = [
    provider(),
    replace(provider('PRV-S-9002'), cargo=(fact(cargo_code='LAPTOP_DESKTOP', supported='yes'),)),
    replace(provider('PRV-S-9003', base='adyar'), cargo=(fact(cargo_code='LAPTOP_DESKTOP', supported='yes'),)),
]


# ---------- three-valued logic ----------
def test_tri_logic():
    assert tri_and(['yes', 'unknown']) == 'unknown' and tri_and(['yes', 'no', 'unknown']) == 'no' and tri_and([]) == 'yes'
    assert tri_or(['no', 'unknown']) == 'unknown' and tri_or(['no', 'yes']) == 'yes' and tri_or([]) == 'unknown'


# ---------- eligibility (T-REC-02) ----------
@pytest.mark.parametrize('p,s,outcome,reason', [
    (provider(), ship(), 'ELIGIBLE', None),
    (provider(status='inactive'), ship(), 'EXCLUDED', 'PROVIDER_INACTIVE'),
    (provider(status='pending_review'), ship(), 'EXCLUDED', 'PROVIDER_PENDING_REVIEW'),
    (provider(cargo='no'), ship(), 'EXCLUDED', 'CARGO_UNSUPPORTED'),
    (provider(cargo='unknown'), ship(), 'UNCONFIRMED', 'CARGO_UNDOCUMENTED'),
    (provider(cargo=None), ship(), 'UNCONFIRMED', 'CARGO_UNDOCUMENTED'),
    (provider(areas=()), ship(), 'UNCONFIRMED', 'AREA_UNDOCUMENTED'),
    (provider(areas=(('zone', 'north'),)), ship(), 'EXCLUDED', 'AREA_NOT_SERVED'),
    (provider(areas=(('locality', 'guindy'),)), ship(), 'EXCLUDED', 'AREA_NOT_SERVED'),  # delivery not covered
    (provider(areas=(('locality', 'guindy'), ('locality', 'adyar'))), ship(), 'ELIGIBLE', None),
    (provider(caps={'SHOCK_PROTECTION': 'no'}), ship(required_capabilities=('SHOCK_PROTECTION',)), 'EXCLUDED', 'CAPABILITY_MISSING:SHOCK_PROTECTION'),
    (provider(caps={}), ship(required_capabilities=('SHOCK_PROTECTION',)), 'UNCONFIRMED', 'CAPABILITY_UNDOCUMENTED:SHOCK_PROTECTION'),
    (provider(caps={'SHOCK_PROTECTION': 'unknown'}), ship(required_capabilities=('SHOCK_PROTECTION',)), 'UNCONFIRMED', 'CAPABILITY_UNDOCUMENTED:SHOCK_PROTECTION'),
    (provider(vehicles=[]), ship(), 'UNCONFIRMED', 'VEHICLE_UNDOCUMENTED'),
    (provider(vehicles=[dict(enclosed='yes', air_suspension='no', payload_kg=None, cargo_len_cm=None, cargo_wid_cm=None, cargo_hgt_cm=None)]),
     ship(), 'UNCONFIRMED', 'VEHICLE_SPEC_UNKNOWN'),
    (provider(vehicles=[dict(enclosed='yes', air_suspension='no', payload_kg=20, cargo_len_cm=200, cargo_wid_cm=150, cargo_hgt_cm=150)]),
     ship(), 'EXCLUDED', 'VEHICLE_TOO_SMALL'),
    (provider(vehicles=[dict(enclosed='yes', air_suspension='no', payload_kg=1000, cargo_len_cm=30, cargo_wid_cm=30, cargo_hgt_cm=30)]),
     ship(), 'EXCLUDED', 'VEHICLE_TOO_SMALL'),
])
def test_eligibility_outcomes(p, s, outcome, reason):
    got, checks = evaluate(p, s, CTX)
    assert got == outcome
    reasons = [c.reason for c in checks if c.reason]
    assert (reason is None and not reasons) or reason in reasons


def test_stale_yes_never_establishes_eligibility():
    p = provider()
    old = replace(p, capabilities=(fact(id='x', provider_id=p.provider_id, capability_code='SHOCK_PROTECTION', available='yes',
                                        valid_until=None, observed_at=date(2025, 1, 1)),))
    outcome, checks = evaluate(old, ship(required_capabilities=('SHOCK_PROTECTION',)), CTX)
    assert outcome == 'UNCONFIRMED' and 'CAPABILITY_STALE:SHOCK_PROTECTION' in [c.reason for c in checks]


def test_expired_validity_is_not_fresh():
    assert not is_fresh(fact(valid_until=date(2026, 11, 30)), CTX)
    assert is_fresh(fact(valid_until=date(2026, 12, 31)), CTX)


def test_conflicting_sources_are_unconfirmed():
    p = provider()
    conflict = replace(p, capabilities=tuple(fact(id=f'x{i}', provider_id=p.provider_id, capability_code='PROTECTIVE_PACKING',
                                                  available=v, valid_until=None, source_id=f'SRC-SYN-00{i}')
                                             for i, v in ((1, 'yes'), (2, 'no'))))
    outcome, checks = evaluate(conflict, ship(required_capabilities=('PROTECTIVE_PACKING',)), CTX)
    assert outcome == 'UNCONFIRMED' and 'CAPABILITY_CONFLICT:PROTECTIVE_PACKING' in [c.reason for c in checks]


# ---------- vehicle-level enclosure ----------
def test_enclosure_claim_cannot_override_open_vehicles():
    p = provider(caps={'ENCLOSED_TRANSPORT': 'yes'}, vehicles=[dict(enclosed='no', air_suspension='unknown', payload_kg=1000,
                                                                    cargo_len_cm=200, cargo_wid_cm=150, cargo_hgt_cm=150)])
    outcome, checks = evaluate(p, ship(required_capabilities=('ENCLOSED_TRANSPORT',)), CTX)
    assert outcome == 'EXCLUDED' and 'ENCLOSED_VEHICLE_UNAVAILABLE' in [c.reason for c in checks]


def test_enclosed_vehicle_must_also_fit():
    p = provider(caps={'ENCLOSED_TRANSPORT': 'yes'}, vehicles=[
        dict(enclosed='yes', air_suspension='no', payload_kg=10, cargo_len_cm=200, cargo_wid_cm=150, cargo_hgt_cm=150),
        dict(enclosed='no', air_suspension='no', payload_kg=1000, cargo_len_cm=200, cargo_wid_cm=150, cargo_hgt_cm=150)])
    outcome, _ = evaluate(p, ship(required_capabilities=('ENCLOSED_TRANSPORT',)), CTX)
    assert outcome == 'EXCLUDED'  # the enclosed van is too small, the big truck is open


def test_open_vehicle_is_eligible_only_when_enclosure_is_optional():
    p = provider(caps={'ENCLOSED_TRANSPORT': 'yes'}, vehicles=[
        dict(enclosed='no', air_suspension='no', payload_kg=1000, cargo_len_cm=200, cargo_wid_cm=150, cargo_hgt_cm=150)
    ])
    s = ship(required_capabilities=('ENCLOSED_TRANSPORT',))
    outcome, checks = evaluate(p, s, CTX)
    assert outcome == 'EXCLUDED' and [c.reason for c in checks if c.reason] == ['ENCLOSED_VEHICLE_UNAVAILABLE']
    assert evaluate(p, replace(s, required_capabilities=()), CTX)[0] == 'ELIGIBLE'


def test_vehicle_fit_orientation_and_volume():
    v = dict(payload_kg=100, cargo_len_cm=50, cargo_wid_cm=60, cargo_hgt_cm=40)
    assert vehicle_fit(v, ship(quantity=1, total_weight_kg=10, dimensions_cm=(60, 40, 50))) == 'yes'  # rotated
    assert vehicle_fit(v, ship(quantity=3, total_weight_kg=10, dimensions_cm=(60, 40, 50))) == 'no'   # volume
    assert vehicle_fit({**v, 'payload_kg': None}, ship(quantity=1, total_weight_kg=10, dimensions_cm=(10, 10, 10))) == 'unknown'


def test_upright_only_cargo_cannot_fit_on_its_side():
    vehicle = dict(payload_kg=550, cargo_len_cm=185, cargo_wid_cm=125, cargo_hgt_cm=135)
    shipment = ship(quantity=1, total_weight_kg=18, dimensions_cm=(90, 12, 145),
                    required_capabilities=('UPRIGHT_TRANSPORT',))
    assert vehicle_fit(vehicle, shipment) == 'no'
    assert vehicle_fit({**vehicle, 'cargo_hgt_cm': 145}, shipment) == 'yes'


def test_intercity_route_must_match_direction_and_cargo():
    shipment = ship()
    ctx = replace(CTX, locality_city={'guindy': 'chennai', 'adyar': 'bengaluru'})
    route = fact(route_id='R', origin_city_id='chennai', destination_city_id='bengaluru',
                 cargo_code='SERVER', data_status='provider_supplied')
    assert evaluate(replace(provider(), routes=(route,)), shipment, ctx)[0] == 'ELIGIBLE'
    assert evaluate(replace(provider(), routes=({**route, 'data_status': 'source_listed'},)), shipment, ctx)[0] == 'ELIGIBLE'
    for unsuitable in ({**route, 'origin_city_id': 'bengaluru', 'destination_city_id': 'chennai'},
                       {**route, 'cargo_code': 'MONITOR'}, {**route, 'data_status': 'stale'}):
        outcome, checks = evaluate(replace(provider(), routes=(unsuitable,)), shipment, ctx)
        assert outcome == 'UNCONFIRMED'
        assert 'INTERCITY_ROUTE_UNDOCUMENTED' in [check.reason for check in checks]
    public = replace(provider(), data_status='source_listed', routes=({**route, 'cargo_code': None, 'data_status': 'source_listed'},))
    result = rank([public], shipment, ctx)
    assert not result['eligible']
    match, = result['unconfirmed']
    assert match['data_status'] == 'source_listed' and match['suggestion_rank'] == 1
    assert 'INTERCITY_CARGO_UNDOCUMENTED' in match['reasons']


def test_listed_service_areas_are_evidence_for_the_places_they_name():
    area = fact(area_id='guindy', area_type='locality', data_status='source_listed')
    p = replace(provider(), data_status='source_listed', areas=(area,))
    outcome, checks = evaluate(p, ship(), CTX)
    assert outcome == 'UNCONFIRMED'
    assert any(c.reason == 'AREA_PARTIALLY_DOCUMENTED' and c.fact_refs for c in checks)


# ---------- independent oracle: no ranked provider may violate a hard constraint ----------
def _oracle_ok(p, s):
    """Straight re-implementation from the written rules, not sharing code with eligibility.py."""
    fresh = lambda r: (AS_OF - r['observed_at']).days <= 180 and not (r.get('valid_until') and AS_OF > r['valid_until'])
    if p.record_status != 'active':
        return False
    if not any(c['cargo_code'] == s.cargo_category and c['supported'] == 'yes' and fresh(c) for c in p.cargo):
        return False
    for code in s.required_capabilities:
        vals = {c['available'] for c in p.capabilities if c['capability_code'] == code and fresh(c)}
        if 'yes' not in vals or 'no' in vals:
            return False
    def covered(loc):
        return any(fresh(a) and ((a['area_type'] == 'locality' and a['area_id'] == loc) or
                                 (a['area_type'] == 'zone' and a['area_id'] == ZONES[loc])) for a in p.areas)
    if not (covered(s.pickup_locality_id) and covered(s.destination_locality_id)):
        return False
    for v in p.vehicles:
        dims = [v['cargo_len_cm'], v['cargo_wid_cm'], v['cargo_hgt_cm']]
        if not fresh(v) or v['payload_kg'] is None or None in dims or v['payload_kg'] < s.total_weight_kg:
            continue
        length, width, height = s.dimensions_cm
        if 'UPRIGHT_TRANSPORT' in s.required_capabilities:
            orientations = [(length, width, height), (width, length, height)]
        else:
            orientations = itertools.permutations(s.dimensions_cm)
        if not any(all(a <= b for a, b in zip(item, dims)) for item in orientations):
            continue
        if s.quantity * s.dimensions_cm[0] * s.dimensions_cm[1] * s.dimensions_cm[2] > dims[0] * dims[1] * dims[2]:
            continue
        if 'ENCLOSED_TRANSPORT' in s.required_capabilities and v['enclosed'] != 'yes':
            continue
        return True
    return False


def random_shipments(n, seed=7):
    rng = random.Random(seed)
    locs, caps = sorted(ZONES), [c['code'] for c in REF['handling_capability']]
    cargo = [c['code'] for c in REF['cargo_category'] if c['in_scope']]
    for i in range(n):
        req = tuple(sorted(rng.sample(caps, rng.choice([0, 0, 1, 2]))))
        pref = tuple(sorted(set(rng.sample(caps, rng.choice([0, 1]))) - set(req)))
        yield ship(shipment_id=f'R{i}', cargo_category=rng.choice(cargo), quantity=rng.randint(1, 6),
                   total_weight_kg=float(rng.choice([5, 40, 300, 900, 2000])),
                   dimensions_cm=tuple(float(rng.choice([20, 40, 60, 120, 160])) for _ in range(3)),
                   pickup_locality_id=rng.choice(locs), destination_locality_id=rng.choice(locs),
                   required_capabilities=req, preferred_capabilities=pref)


def test_no_hard_constraint_violations_over_2000_random_shipments():
    ranked_total = 0
    for s in random_shipments(2000):
        result = rank(PROVIDERS, s, CTX)
        ranked_total += len(result['eligible'])
        for e in result['eligible']:
            p = next(p for p in PROVIDERS if p.provider_id == e['provider_id'])
            assert _oracle_ok(p, s), (s, e['provider_id'])
        # and the oracle agrees about who is eligible
        assert {e['provider_id'] for e in result['eligible']} == {p.provider_id for p in PROVIDERS if _oracle_ok(p, s)}
    assert ranked_total > 0  # the property was exercised


# ---------- ranking (T-REC-03/09/10/11/12) ----------
SOUTH = ship(cargo_category='LAPTOP_DESKTOP', pickup_locality_id='adyar', destination_locality_id='guindy')


def test_determinism_under_shuffled_input():
    expected = json.dumps(rank(PROVIDERS, SOUTH, CTX), sort_keys=True, default=str)
    rng = random.Random(1)
    for _ in range(100):
        shuffled = PROVIDERS[:]
        rng.shuffle(shuffled)
        assert json.dumps(rank(shuffled, SOUTH, CTX), sort_keys=True, default=str) == expected


def test_tie_break_by_provider_id():
    a, b = provider('PRV-S-9002'), provider('PRV-S-9001')
    r = rank([a, b], ship(), CTX)
    assert [e['provider_id'] for e in r['eligible']] == ['PRV-S-9001', 'PRV-S-9002']
    assert r['eligible'][0]['score'] == r['eligible'][1]['score']


def test_every_result_explains_itself():
    r = rank(PROVIDERS, SOUTH, CTX)
    assert r['eligible']
    for e in r['eligible']:
        assert set(e['factors']) == set(config.WEIGHTS)
        assert all({'value', 'weight', 'contribution', 'detail'} <= set(f) for f in e['factors'].values())
        assert abs(sum(f['contribution'] for f in e['factors'].values()) * 100 - e['score']) < 0.1
        assert all(c['result'] == 'yes' for c in e['checks'])
    for e in r['unconfirmed'] + r['excluded']:
        assert e['reasons']


def test_graph_unavailable_is_reported_and_weights_renormalised():
    r = rank(PROVIDERS, SOUTH, CTX, 'HYBRID')
    assert r['degraded'] == ['graph_corroboration']
    e = r['eligible'][0]
    assert e['factors']['graph_corroboration']['weight'] == 0
    assert abs(sum(f['weight'] for f in e['factors'].values()) - 1) < 1e-6


def test_strategies():
    b1 = rank(PROVIDERS, SOUTH, CTX, 'B1')
    assert 'graph_corroboration' not in b1['eligible'][0]['factors'] and b1['degraded'] == []
    hybrid = rank(PROVIDERS, SOUTH, CTX, 'HYBRID')
    assert [e['provider_id'] for e in b1['eligible']] == [e['provider_id'] for e in hybrid['eligible']]
    b0 = rank(PROVIDERS, SOUTH, CTX, 'B0')
    assert {e['provider_id'] for e in b0['eligible']} == {e['provider_id'] for e in b1['eligible']}
    with pytest.raises(ValueError):
        rank(PROVIDERS, SOUTH, CTX, 'MAGIC')


def test_preferred_capability_raises_score_but_is_not_required():
    with_pref = provider('PRV-S-9001', caps={'SHOCK_PROTECTION': 'yes'})
    without = provider('PRV-S-9002', caps={'SHOCK_PROTECTION': 'no'})
    r = rank([without, with_pref], ship(preferred_capabilities=('SHOCK_PROTECTION',)), CTX)
    assert [e['provider_id'] for e in r['eligible']] == ['PRV-S-9001', 'PRV-S-9002']


def test_empty_state_explains_why():
    r = rank(PROVIDERS, ship(pickup_locality_id='ennore', destination_locality_id='siruseri'), CTX)
    if not r['eligible']:
        assert 'could not be confirmed' in r['empty_state']
    assert rank([], ship(), CTX)['empty_state'] == 'No providers are available in this data set.'


def test_unknown_vehicle_attributes_score_below_known_yes():
    known = provider('PRV-S-9001')
    unknown = provider('PRV-S-9002', vehicles=[dict(enclosed='unknown', air_suspension='unknown', payload_kg=1000,
                                                    cargo_len_cm=200, cargo_wid_cm=150, cargo_hgt_cm=150)])
    r = rank([unknown, known], ship(), CTX)
    assert r['eligible'][0]['provider_id'] == 'PRV-S-9001'


# ---------- architecture guard (T-ARCH-01) ----------
def test_recommendation_never_imports_llm_or_graphrag():
    pkg = Path(__file__).resolve().parents[1] / 'app' / 'recommendation'
    for py in pkg.glob('*.py'):
        for node in ast.walk(ast.parse(py.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ''] if isinstance(node, ast.ImportFrom) else []
            assert not any(n.startswith(('app.llm', 'app.graphrag')) for n in names), py.name


# ---------- metrics ----------
def test_metrics_known_values():
    rel = {'a': 2, 'b': 0, 'c': 1}
    ranked = ['b', 'a', 'c']
    assert precision_at_k(ranked, rel, 2) == 0.5
    assert recall_at_k(ranked, rel, 2) == 0.5
    assert reciprocal_rank(ranked, rel) == 0.5
    assert hit_at_k(ranked, rel, 1) == 0.0
    assert abs(ndcg_at_k(['a', 'c', 'b'], rel, 3) - 1.0) < 1e-9
    assert ndcg_at_k(ranked, {'x': 0}, 3) is None and recall_at_k(ranked, {}, 3) is None
    assert summarise([{'m': 1.0}, {'m': None}, {'m': 0.0}]) == {'m': 0.5, 'queries': 3}


def test_evaluation_queries_all_parse_and_sheet_hides_scores(tmp_path):
    from app.recommendation.evaluate import make_sheet, queries, run
    assert queries(ROOT) == []
    n = make_sheet(ROOT, tmp_path / 'sheet.csv')
    header = (tmp_path / 'sheet.csv').read_text().splitlines()[0]
    assert n == 0 and 'score' not in header and 'rank' not in header
    assert run(ROOT)['status'] == 'no human judgments yet'


def test_labelled_sheet_import_validates_grades(tmp_path):
    import csv
    from app.recommendation.evaluate import import_sheet, make_sheet
    sheet = tmp_path / 'sheet.csv'
    make_sheet(ROOT, sheet)
    rows = list(csv.DictReader(sheet.open()))
    for r in rows:
        r['grade_0_1_2'] = '1'
    assert rows == []
    rows = [{'row': 'test', 'query_id': 'q1', 'provider_id': 'p1', 'grade_0_1_2': '1'}]
    with sheet.open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    assert import_sheet(sheet, tmp_path / 'j.json', 'tester') == len(rows)
    rows[0]['grade_0_1_2'] = '5'
    with sheet.open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    with pytest.raises(ValueError):
        import_sheet(sheet, tmp_path / 'j.json', 'tester')
