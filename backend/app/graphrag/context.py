"""Builds the bounded evidence package (FR-RAG-01, BR-05, NFR-PERF-03).

Items come only from: the stored ranking run (read-only match factors and hard-check results), structured facts
(Neo4j or PostgreSQL, via Phase 5 evidence retrieval) and retrieved passages. Each item has a package-unique id
(E1, E2, ...), its provider, kind, provenance and staleness flag.
"""
from datetime import date, datetime

from app.graphrag.fallback import match_summary

MAX_ITEMS_PER_PROVIDER = 12
MAX_CHARS = 12000           # ~3k tokens
STALE_DAYS = 180


def _day(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return date.fromisoformat(str(v)[:10])


def _fact_text(pid, f):
    if f['kind'] == 'capability':
        return f"{pid} handling capability {f['code']} = {f['value']}"
    if f['kind'] == 'cargo':
        return f"{pid} cargo category {f['code']} supported = {f['value']}"
    if f['kind'] == 'area':
        return f"{pid} serves {f['value']} '{f['code']}'"
    if f['kind'] == 'route':
        cargo = f"Cargo category {f['cargo_code']} is listed." if f['cargo_code'] else 'Cargo-specific coverage is undocumented.'
        return f"{pid} lists {f['origin']} to {f['destination']}. {cargo} Recorded scope: {f['scope']}"
    if f['kind'] == 'vehicle':
        return (f"{pid} vehicle {f['code']} ({f.get('category')}): enclosed = {f.get('enclosed')}, "
                f"payload_kg = {f.get('payload_kg')}")
    return f"{pid} {f['kind']} {f.get('code')} = {f.get('value')}"


def build_package(run: dict, shipment: dict, evidence: dict, provider_ids: list[str], as_of: date) -> dict:
    entries = {e['provider_id']: e for e in run['eligible'] + run['unconfirmed'] + run['excluded']}
    items, providers, n = [], [], 0

    def add(pid, kind, text, **meta):
        nonlocal n
        n += 1
        observed = _day(meta.get('observed_at'))
        item = {'id': f'E{n}', 'provider_id': pid, 'kind': kind, 'text': text,
                'stale': bool(observed and (as_of - observed).days > STALE_DAYS), **meta}
        if item.get('observed_at') is not None:
            item['observed_at'] = str(item['observed_at'])[:10]
        items.append(item)

    by_pid = {p['provider_id']: p for p in evidence['providers']}
    for pid in provider_ids:
        e = entries[pid]
        outcome = 'eligible' if pid in {x['provider_id'] for x in run['eligible']} else \
            'unconfirmed' if pid in {x['provider_id'] for x in run['unconfirmed']} else 'excluded'
        start = len(items)
        if outcome == 'eligible':
            factors = ', '.join(f"{k} {v['value']}" for k, v in e['factors'].items() if v['value'] is not None)
            add(pid, 'match', f"{pid} is rank {e['rank']} with relative score {e['score']} ({e['band']}); "
                              f"factors: {factors}. Ranking is computed by the deterministic engine.",
                outcome='eligible', factor_text=factors,
                factor_values={k: v['value'] for k, v in e['factors'].items() if v['value'] is not None})
        else:
            add(pid, 'match', match_summary(outcome, e.get('reasons', [])), outcome=outcome)
        facts = by_pid.get(pid, {}).get('facts', [])
        rank_kind = {'capability': 0, 'cargo': 1, 'route': 2, 'area': 3, 'vehicle': 4}
        for f in sorted(facts, key=lambda f: (rank_kind.get(f['kind'], 9), str(f.get('code')))):
            add(pid, 'fact', _fact_text(pid, f), fact_kind=f['kind'], code=f.get('code'), value=f.get('value'),
                source_id=f.get('source_id'), data_status=f.get('data_status'), observed_at=f.get('observed_at'))
        for p in by_pid.get(pid, {}).get('passages', []):
            add(pid, 'passage', p['text'], chunk_id=p['chunk_id'], similarity=p['similarity'],
                tags=p.get('capabilities', []), source_id=p.get('source_id'), data_status=p.get('data_status'),
                observed_at=p.get('observed_at'))
        # Bound per provider: keep the match item, then facts and passages in order.
        if len(items) - start > MAX_ITEMS_PER_PROVIDER:
            del items[start + MAX_ITEMS_PER_PROVIDER:]
        # Conflicts: the same capability recorded yes and no.
        caps = {}
        for it in items[start:]:
            if it.get('fact_kind') == 'capability':
                caps.setdefault(it['code'], set()).add(it['value'])
        providers.append({'provider_id': pid, 'outcome': outcome, 'rank': e.get('rank'),
                          'conflicts': sorted(c for c, v in caps.items() if {'yes', 'no'} <= v)})
    # Global bound: drop lowest-similarity passages first until within MAX_CHARS.
    while sum(len(i['text']) for i in items) > MAX_CHARS:
        passages = [i for i in items if i['kind'] == 'passage']
        if not passages:
            break
        items.remove(min(passages, key=lambda i: i['similarity']))
    return {'shipment': {k: shipment[k] for k in ('cargo_category', 'quantity', 'total_weight_kg', 'pickup_locality_id',
                                                   'destination_locality_id', 'required_capabilities',
                                                   'preferred_capabilities')},
            'as_of': as_of.isoformat(), 'providers': providers, 'items': items,
            'facts_source': evidence.get('facts_source'), 'degraded': evidence.get('degraded', [])}


def render_prompt(package: dict, mode: str, question: str | None) -> str:
    s = package['shipment']
    lines = ['<shipment>',
             f"cargo {s['cargo_category']} x{s['quantity']}, total {s['total_weight_kg']} kg, "
             f"{s['pickup_locality_id']} -> {s['destination_locality_id']}; required handling: "
             f"{', '.join(s['required_capabilities']) or 'none'}; preferred: {', '.join(s['preferred_capabilities']) or 'none'}",
             '</shipment>', '<evidence>']
    for i in package['items']:
        meta = f"provider={i['provider_id']} kind={i['kind']}"
        if i.get('data_status'):
            meta += f" status={i['data_status']}"
        if i.get('observed_at'):
            meta += f" observed={i['observed_at']}{' STALE' if i['stale'] else ''}"
        lines.append(f"[{i['id']}] ({meta}) {i['text']}")
    lines.append('</evidence>')
    for p in package['providers']:
        if p['conflicts']:
            lines.append(f"Note: {p['provider_id']} has conflicting sources for {', '.join(p['conflicts'])}.")
    pids = ', '.join(p['provider_id'] for p in package['providers'])
    if mode == 'compare':
        task = f'Compare how the evidence supports each of these providers for this shipment: {pids}. Do not say which is better.'
    else:
        task = f'Explain, for each of these providers, which shipment needs the evidence supports and what is missing: {pids}.'
    lines.append(f'<task>{task}</task>')
    if question:
        lines.append(f'<user_question>{question}</user_question>')
        lines.append('Answer the user question only from the evidence, as claims.')
    return '\n'.join(lines)
