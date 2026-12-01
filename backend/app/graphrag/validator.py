"""Validates LLM output before anything is shown (FR-RAG-06/07, NFR-AI-01..06, BR-01/04/06/07).

The validator never adds facts. It removes or qualifies; it cannot make a claim stronger.
"""
import re

from pydantic import ValidationError

from app.graphrag.schema import ExplanationOut

BANNED = re.compile(r'\b(insur\w*|guarantee\w*|certif\w*|verified|available now|cheapest|lowest price|safest|'
                    r'best|most reliable|trusted)\b', re.I)
RANKING = re.compile(r'\b(better than|superior|worse than|rank(?:ed|s|ing)?|top choice|first choice|should choose|'
                     r'prefer\w* over|recommend\w* over|number one|#1)\b', re.I)
PRICE = re.compile(r'(₹|\brs\.?\s?\d|\binr\b|\brupees?\b|\bprice\w*\b|\bcost\w*\b|\bquote\w*\b|\bfee\w*\b)', re.I)


def validate(raw_text: str, package: dict) -> tuple[dict | None, dict]:
    report = {'issues': [], 'claims_in': 0, 'claims_kept': 0, 'cited_in': 0, 'cited_valid': 0}
    try:
        out = ExplanationOut.model_validate_json(raw_text)
    except ValidationError as exc:
        report['issues'].append({'code': 'INVALID_OUTPUT', 'detail': exc.errors()[0]['msg'][:120]})
        report['status'] = 'failed'
        return None, report

    items = {i['id']: i for i in package['items']}
    allowed = {p['provider_id'] for p in package['providers']}
    kept = []
    for c in out.claims:
        report['claims_in'] += 1
        report['cited_in'] += len(c.evidence_ids)
        issue = lambda code: report['issues'].append({'code': code, 'provider_id': c.provider_id, 'text': c.text[:160]})
        if c.provider_id not in allowed:
            issue('UNKNOWN_PROVIDER'); continue
        if BANNED.search(c.text):
            issue('BANNED_TERM'); continue
        if RANKING.search(c.text):
            issue('RANKING_LANGUAGE'); continue
        if PRICE.search(c.text):
            issue('PRICE_CLAIM'); continue
        valid = [e for e in dict.fromkeys(c.evidence_ids) if e in items and items[e]['provider_id'] == c.provider_id]
        report['cited_valid'] += len(valid)
        if len(valid) < len(c.evidence_ids):
            bad = [e for e in c.evidence_ids if e not in valid]
            issue('INVALID_CITATION:' + ','.join(bad))
        kind, text = c.kind, c.text
        if kind in ('supported', 'stale', 'conflict') and not valid:
            issue('UNSUPPORTED_CLAIM'); continue
        if valid and any(items[e]['stale'] for e in valid) and kind == 'supported':
            kind, text = 'stale', text.rstrip('.') + ' (evidence older than 180 days; verify directly).'
            issue('QUALIFIED_STALE')
        kept.append({'provider_id': c.provider_id, 'text': text, 'evidence_ids': valid, 'kind': kind,
                     'evidence': [{'id': e, 'kind': items[e]['kind'], 'source_id': items[e].get('source_id'),
                                   'data_status': items[e].get('data_status'), 'chunk_id': items[e].get('chunk_id'),
                                   'observed_at': items[e].get('observed_at')} for e in valid]})
    summary = out.summary
    if BANNED.search(summary) or RANKING.search(summary) or PRICE.search(summary):
        report['issues'].append({'code': 'SUMMARY_REPLACED'})
        summary = 'Explanation of the documented evidence for each selected provider. Order is set by the ranking engine.'
    missing = [m for m in out.missing_information if not (BANNED.search(m) or PRICE.search(m))]
    report['claims_kept'] = len(kept)
    supported = [k for k in kept if k['kind'] == 'supported']
    if not kept:
        report['status'] = 'failed'
        return None, report
    report['status'] = 'grounded' if not report['issues'] and supported else 'partially_grounded'
    return {'summary': summary, 'claims': kept, 'missing_information': missing}, report
