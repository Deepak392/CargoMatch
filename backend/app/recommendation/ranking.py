"""Deterministic ranking (FR-REC-03/04/09/10/11/12). A pure function of (providers, shipment, context, config).

Strategies:
  B0     - baseline: number of requested capabilities with fresh 'yes', then provider_id
  B1     - weighted structured factors, graph factor excluded
  HYBRID - B1 + graph corroboration (falls back to B1 and is marked degraded while the graph is unavailable)
"""
from app.recommendation import config
from app.recommendation.eligibility import check_capability, evaluate
from app.recommendation.factors import FACTORS
from app.recommendation.model import YES, Context, ProviderFacts, Shipment


def _band(score100):
    return next(label for threshold, label in config.BANDS if score100 >= threshold)


def _b0_count(p, s, ctx):
    codes = set(s.required_capabilities) | set(s.preferred_capabilities)
    return sum(check_capability(p, c, ctx).result == YES for c in codes)


def _suggestion_key(p, entry, s, ctx, strategy):
    checks = {check['check']: check for check in entry['checks']}
    cargo = checks['cargo']['result'] == YES
    route = checks.get('intercity_route') or checks['service_area']
    coverage = route['result'] == YES
    advertised = not coverage and bool(route['fact_refs'])
    capabilities = _b0_count(p, s, ctx)
    if not (cargo or coverage or advertised or capabilities):
        return None
    graph = FACTORS['graph_corroboration'](p, s, ctx)[0] if strategy == 'HYBRID' else None
    return (-int(cargo) - int(coverage), -int(cargo), -int(advertised), -capabilities,
            len(entry['reasons']), -(graph or 0), p.provider_id)


def rank(providers: list[ProviderFacts], s: Shipment, ctx: Context, strategy: str = 'HYBRID') -> dict:
    if strategy not in config.STRATEGIES:
        raise ValueError(f'unknown strategy {strategy}')
    eligible, unconfirmed, excluded, suggestions = [], [], [], []
    for p in sorted(providers, key=lambda p: p.provider_id):  # input order never matters
        outcome, checks = evaluate(p, s, ctx)
        reasons = sorted(c.reason for c in checks if c.reason and c.result != YES)
        entry = {'provider_id': p.provider_id, 'name': p.name, 'data_status': p.data_status,
                 'checks': [{'check': c.name, 'result': c.result, 'reason': c.reason, 'fact_refs': sorted(c.fact_refs)}
                            for c in checks]}
        if outcome == 'ELIGIBLE':
            eligible.append((p, entry))
        else:
            entry['reasons'] = reasons
            if outcome == 'UNCONFIRMED':
                key = _suggestion_key(p, entry, s, ctx, strategy)
                if key is None:
                    unconfirmed.append(entry)
                else:
                    suggestions.append((key, entry))
            else:
                excluded.append(entry)

    suggested = [{**entry, 'suggestion_rank': i} for i, (_, entry) in enumerate(sorted(suggestions), 1)]
    unconfirmed = suggested + unconfirmed

    use = [k for k in config.WEIGHTS if not (strategy == 'B1' and k == 'graph_corroboration')]
    degraded, ranked = set(), []
    for p, entry in eligible:
        values = {k: FACTORS[k](p, s, ctx) for k in use}
        for k, (v, _) in values.items():
            if v is None:
                degraded.add(k)
        entry['_values'] = values
        ranked.append((p, entry))

    active = [k for k in use if k not in degraded]
    total_w = sum(config.WEIGHTS[k] for k in active)
    for p, entry in ranked:
        values = entry.pop('_values')
        factors = {}
        for k in use:
            v, detail = values[k]
            w = config.WEIGHTS[k] / total_w if k in active else 0.0
            factors[k] = {'value': None if v is None else round(v, 6), 'weight': round(w, 6),
                          'contribution': round((v or 0.0) * w, 6), 'detail': detail}
        score = sum(f['contribution'] for f in factors.values())
        entry['factors'] = factors
        entry['score'] = round(score * 100, 1)
        entry['band'] = _band(entry['score'])
        entry['b0_matched_capabilities'] = _b0_count(p, s, ctx)
        entry['_key'] = (round(score, 6), factors['capability_fit']['value'])

    if strategy == 'B0':
        ranked.sort(key=lambda pe: (-pe[1]['b0_matched_capabilities'], pe[0].provider_id))
    else:
        ranked.sort(key=lambda pe: (-pe[1]['_key'][0], -pe[1]['_key'][1], pe[0].provider_id))
    results = []
    for i, (_, entry) in enumerate(ranked, start=1):
        entry.pop('_key')
        results.append({'rank': i, **entry})

    by_reason = {}
    for e in unconfirmed + excluded:
        for r in e['reasons']:
            by_reason[r] = by_reason.get(r, 0) + 1
    return {
        'strategy': strategy,
        'config_version': config.VERSION,
        'weights': {k: config.WEIGHTS[k] for k in use},
        'as_of': ctx.as_of.isoformat(),
        'degraded': sorted(degraded),
        'counts': {'eligible': len(results), 'unconfirmed': len(unconfirmed), 'excluded': len(excluded),
                   'by_reason': dict(sorted(by_reason.items()))},
        'eligible': results,
        'unconfirmed': unconfirmed,
        'excluded': excluded,
        'empty_state': None if results else _empty_message(unconfirmed, excluded, by_reason),
        'notes': ['Scores are relative within this search, not absolute quality ratings.',
                  'Potential matches have relevant evidence and at least one requirement that needs confirmation.'],
    }


def _empty_message(unconfirmed, excluded, by_reason):
    if not unconfirmed and not excluded:
        return 'No providers are available in this data set.'
    top = ', '.join(f'{k} ({v})' for k, v in sorted(by_reason.items(), key=lambda kv: (-kv[1], kv[0]))[:3])
    return (f'No provider has documented evidence for every requirement. {len(unconfirmed)} could not be confirmed '
            f'and {len(excluded)} did not meet a requirement. Most common reasons: {top}.')
