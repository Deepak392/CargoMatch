"""Applies the relevance rubric (docs/DATA_STRATEGY.md §7) to raw provider JSON records.

Deliberately independent of app.recommendation (no shared code), so labels are not produced by the ranker.

  2 = satisfies every hard need with fresh documented facts AND documents at least one requested *preferred*
      capability, or has a document passage describing a requested capability (or, when no handling is
      requested, a passage about the cargo type)
  1 = satisfies every hard need, little extra evidence
  0 = fails a hard need, or a hard need cannot be judged from the record (unknown / stale / conflicting)

Limitations (state these wherever the metrics are reported):
  - Labels are rubric-derived by the developer (Claude), not independent human judgments.
  - Hard needs and corroboration overlap with what the ranker and the graph factor measure, so agreement is
    partly built in; the metrics show consistency with the rubric, not real-world relevance.
"""
import json
from datetime import date
from pathlib import Path


def _fresh(observed: str, as_of: date, valid_until: str | None = None) -> bool:
    if (as_of - date.fromisoformat(observed)).days > 180:
        return False
    return not (valid_until and as_of > date.fromisoformat(valid_until))


def _known_yes(rows, key, as_of):
    vals = {r[key] for r in rows if _fresh(r['observed_at'], as_of, r.get('valid_until'))}
    return 'yes' in vals and 'no' not in vals


def hard_ok(rec: dict, s: dict, zone_of: dict, as_of: date) -> bool:
    if rec['record_status'] != 'active':
        return False
    if not _known_yes([c for c in rec['cargo_support'] if c['code'] == s['cargo_category']], 'supported', as_of):
        return False
    for code in s['required_capabilities']:
        if not _known_yes([c for c in rec['capabilities'] if c['code'] == code], 'available', as_of):
            return False
    areas = [a for a in rec['service_areas'] if _fresh(a['observed_at'], as_of)]
    for loc in (s['pickup_locality_id'], s['destination_locality_id']):
        if not any((a['type'] == 'locality' and a['id'] == loc) or (a['type'] == 'zone' and a['id'] == zone_of[loc])
                   for a in areas):
            return False
    item = sorted(s['dimensions_cm'])
    item_volume = s['dimensions_cm'][0] * s['dimensions_cm'][1] * s['dimensions_cm'][2]
    for v in rec['vehicles']:
        if not _fresh(v['observed_at'], as_of) or v.get('payload_kg') is None or not v.get('cargo_dims_cm'):
            continue
        space = v['cargo_dims_cm']
        if (v['payload_kg'] >= s['total_weight_kg'] and all(a <= b for a, b in zip(item, sorted(space)))
                and s['quantity'] * item_volume <= space[0] * space[1] * space[2]
                and ('ENCLOSED_TRANSPORT' not in s['required_capabilities'] or v['enclosed'] == 'yes')):
            return True
    return False


def grade(rec: dict, s: dict, zone_of: dict, as_of: date) -> int:
    if not hard_ok(rec, s, zone_of, as_of):
        return 0
    preferred = any(_known_yes([c for c in rec['capabilities'] if c['code'] == code], 'available', as_of)
                    for code in s['preferred_capabilities'])
    requested = set(s['required_capabilities']) | set(s['preferred_capabilities'])
    # A corroborating passage describes a requested capability; only when no handling is requested does a
    # passage about the cargo type count.
    tags = [t for d in rec['documents'] if _fresh(d['observed_at'], as_of) for t in d.get('chunk_tags', [])]
    if requested:
        corroborated = any(set(t.get('capabilities', [])) & requested for t in tags)
    else:
        corroborated = any(s['cargo_category'] in t.get('cargo', []) for t in tags)
    return 2 if preferred or corroborated else 1


def label_all(root: Path, shipments: dict, as_of: date) -> dict:
    ref = json.loads((root / 'reference/taxonomy.json').read_text(encoding='utf-8'))
    zone_of = {loc['locality_id']: loc['zone_id'] for loc in ref['locality']}
    records = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((root / 'synthetic/providers').glob('*.json'))]
    return {qid: {r['provider_id']: grade(r, s, zone_of, as_of) for r in records} for qid, s in shipments.items()}
