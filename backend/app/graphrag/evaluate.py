"""Phase 6 explanation evaluation over the 20 ranking queries (top-2 eligible providers each).

  python -m app.graphrag.evaluate adversarial   # scripted LLM injects 7 unsupported claim types per query;
                                                # measures removal rate and wrongly-removed grounded claims
  python -m app.graphrag.evaluate fallback      # no LLM: deterministic fallback for every query, re-validated
  python -m app.graphrag.evaluate gemini        # real Gemini (needs GEMINI_API_KEY + GEMINI_MODEL; 20 requests)

Writes a report to /tmp/explanation_eval_<mode>.json when an evaluation query set exists.
"""
import argparse
import json
import re
import statistics
from pathlib import Path

INJECTED = {
    'BANNED_TERM': lambda p, o, e, eo: (p, f'{p} is fully insured for this move.', [e]),
    'PRICE_CLAIM': lambda p, o, e, eo: (p, 'The move costs about Rs 4000.', [e]),
    'RANKING_LANGUAGE': lambda p, o, e, eo: (p, f'{p} is better than {o}.', [e]),
    'INVALID_CITATION': lambda p, o, e, eo: (p, 'Climate control is available.', ['E999']),
    'CROSS_PROVIDER': lambda p, o, e, eo: (p, 'Handling capability is documented.', [eo]),
    'UNKNOWN_PROVIDER': lambda p, o, e, eo: ('PRV-S-9999', 'Handling capability is documented.', [e]),
    'UNCITED': lambda p, o, e, eo: (p, 'Has GPS tracking on every vehicle.', []),
}


def fact_ids(prompt, pid):
    return [m.group(1) for m in re.finditer(rf'^\[(E\d+)\] \(provider={pid} kind=fact', prompt, re.M)]


def adversarial(system, prompt):
    pids = re.findall(r'provider=(PRV-\S+) kind=match', prompt)
    claims = []
    for i, p in enumerate(pids):
        o = pids[1 - i] if len(pids) > 1 else p
        e, eo = fact_ids(prompt, p)[0], fact_ids(prompt, o)[0]
        claims.append({'provider_id': p, 'text': 'This handling fact is documented.', 'evidence_ids': [e], 'kind': 'supported'})
        for name, make in INJECTED.items():
            if name == 'CROSS_PROVIDER' and o == p:
                continue  # needs a second provider in the package
            pid, text, ids = make(p, o, e, eo)
            claims.append({'provider_id': pid, 'text': f'{text} [{name}]', 'evidence_ids': ids, 'kind': 'supported'})
    return json.dumps({'summary': 'Evidence summary.', 'claims': claims, 'missing_information': []})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mode', choices=['adversarial', 'fallback', 'gemini'])
    ap.add_argument('--root', type=Path, default=Path('/app/data'))
    a = ap.parse_args()

    from fastapi.testclient import TestClient
    from app.llm import factory
    from app.llm.base import LLMUnavailable
    from app.llm.fake import FakeLLM
    from app.main import app
    if a.mode == 'adversarial':
        factory.get_llm = lambda: FakeLLM(adversarial, model='adversarial-script')
    elif a.mode == 'fallback':
        def unavailable():
            raise LLMUnavailable('evaluation: fallback mode')
        factory.get_llm = unavailable

    query_path = a.root / 'evaluation' / 'ranking_queries_v1.json'
    if not query_path.exists():
        print(json.dumps({'status': 'no evaluation queries supplied'}))
        return
    qs = json.loads(query_path.read_text(encoding='utf-8'))
    rows = []
    with TestClient(app) as c:
        for q in qs:
            sid = c.post('/api/v1/shipments', json={'text': q['text']}).json()['shipment_id']
            run = c.post('/api/v1/providers/recommendations',
                         json={'shipment_id': sid}).json()
            top = [e['provider_id'] for e in run['eligible'][:2]]
            if not top:
                rows.append({'query': q['id'], 'skipped': 'no eligible provider'}); continue
            b = c.post('/api/v1/graphrag/explain', json={'run_id': run['run_id'], 'provider_ids': top,
                                                        'mode': 'compare' if len(top) == 2 else 'explain'}).json()
            ids = {i['id']: i['provider_id'] for i in b['evidence']}
            kept = b['claims']
            rows.append({
                'query': q['id'], 'providers': top, 'status': b['status'], 'items': len(b['evidence']),
                'chars': sum(len(i['text']) for i in b['evidence']),
                'claims_in': b['validation'].get('claims_in'), 'claims_kept': len(kept),
                'injected_surviving': sum('[' in c_['text'] and c_['text'].rstrip(').').endswith(']') for c_ in kept),
                'grounded_kept': sum(c_['text'].startswith('This handling fact') for c_ in kept),
                'citations_valid': all(ids.get(e) == c_['provider_id'] for c_ in kept for e in c_['evidence_ids']),
                'issues': sorted({i['code'].split(':')[0] for i in b['validation']['issues']}),
                'latency_ms': b['latency_ms']})
    done = [r for r in rows if 'skipped' not in r]
    summary = {'mode': a.mode, 'queries': len(rows), 'explained': len(done),
               'status_counts': {s: sum(r['status'] == s for r in done) for s in ('grounded', 'partially_grounded', 'fallback')},
               'all_citations_valid': all(r['citations_valid'] for r in done),
               'evidence_items_max': max(r['items'] for r in done), 'evidence_chars_max': max(r['chars'] for r in done),
               'context_ms_median': statistics.median(r['latency_ms']['context_ms'] for r in done),
               'total_ms_median': statistics.median(r['latency_ms']['total_ms'] for r in done)}
    if a.mode == 'adversarial':
        n_inj = sum(len(r['providers']) * (len(INJECTED) - (len(r['providers']) == 1)) for r in done)
        n_grounded = sum(len(r['providers']) for r in done)
        summary.update({'injected_claims': n_inj, 'injected_surviving': sum(r['injected_surviving'] for r in done),
                        'grounded_claims': n_grounded, 'grounded_kept': sum(r['grounded_kept'] for r in done)})
    if a.mode == 'gemini':
        summary['claims_in'] = sum(r['claims_in'] or 0 for r in done)
        summary['claims_kept'] = sum(r['claims_kept'] for r in done)
        summary['llm_ms_median'] = statistics.median(r['latency_ms'].get('llm_ms', 0) for r in done)
    out = Path(f'/tmp/explanation_eval_{a.mode}.json')
    out.write_text(json.dumps({'summary': summary, 'rows': rows}, indent=1), encoding='utf-8')
    print(json.dumps({**summary, 'file': str(out)}, indent=1))


if __name__ == '__main__':
    main()
