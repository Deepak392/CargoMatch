"""Deterministic explanation when the LLM is unavailable or its output fails validation (NFR-REL-03).
Built only from the evidence package; clearly labelled as system-generated."""

LABEL = 'Evidence summary'
FACTOR_NAMES = {'capability_fit': 'handling capabilities', 'vehicle_suitability': 'vehicle suitability',
                'geographic_fit': 'area coverage', 'cargo_compatibility': 'cargo experience',
                'graph_corroboration': 'document corroboration'}
REASON_TEXT = {
    'CAPABILITY_UNDOCUMENTED': 'No evidence of {capability}',
    'CAPABILITY_MISSING': 'Provider does not offer {capability}',
    'CARGO_UNDOCUMENTED': 'Support for this cargo type is undocumented',
    'INTERCITY_CARGO_UNDOCUMENTED': 'The route is advertised, but coverage for this cargo is undocumented',
    'INTERCITY_ROUTE_UNDOCUMENTED': 'Coverage for this intercity route is undocumented',
    'VEHICLE_UNDOCUMENTED': 'No vehicle information is documented',
    'VEHICLE_SPEC_UNKNOWN': 'Vehicle size or payload is undocumented',
}


def human(code: str) -> str:
    return code.replace('_', ' ').lower().replace('antistatic', 'anti-static')


def factor_sentence(values: dict) -> str:
    return ', '.join(f"{FACTOR_NAMES.get(k, human(k))} {round(v * 100)}%" for k, v in values.items())


def match_summary(outcome: str, reasons: list[str]) -> str:
    summary = 'This match needs provider confirmation.' if outcome == 'unconfirmed' else 'This provider did not pass the shipment checks.'
    for reason in reasons:
        code, _, capability = reason.partition(':')
        detail = REASON_TEXT.get(code, human(reason.replace(':', ' ')).capitalize())
        summary += ' ' + detail.format(capability=human(capability)) + '.'
    return summary


def fallback(package: dict, reason: str) -> dict:
    req = set(package['shipment']['required_capabilities'])
    pref = set(package['shipment']['preferred_capabilities'])
    claims, missing = [], []
    by_pid = {}
    for i in package['items']:
        by_pid.setdefault(i['provider_id'], []).append(i)
    for p in package['providers']:
        pid, its = p['provider_id'], by_pid.get(p['provider_id'], [])
        match = next((i for i in its if i['kind'] == 'match'), None)
        if match:
            text = (f"Passed every hard requirement. Match factors: {factor_sentence(match.get('factor_values') or {}) or 'n/a'}."
                    if match.get('outcome') == 'eligible' else match['text'])
            claims.append({'provider_id': pid, 'kind': 'supported', 'evidence_ids': [match['id']], 'text': text,
                           'evidence': [{'id': match['id'], 'kind': 'match'}]})
        for code in sorted(req | pref):
            facts = [i for i in its if i.get('fact_kind') == 'capability' and i.get('code') == code]
            yes = [i for i in facts if i.get('value') == 'yes']
            if code in p['conflicts']:
                kind, text = 'conflict', f'Sources disagree on {human(code)}; verify directly.'
                ids = [i['id'] for i in facts]
            elif yes:
                stale = any(i['stale'] for i in yes)
                kind = 'stale' if stale else 'supported'
                text = f"{human(code).capitalize()} is recorded as available" + (' (older than 180 days; verify directly).' if stale else '.')
                ids = [i['id'] for i in yes]
            else:
                kind, text, ids = 'missing', f'No current evidence of {human(code)}' + (' (required).' if code in req else ' (preferred).'), []
            claims.append({'provider_id': pid, 'kind': kind, 'text': text, 'evidence_ids': ids,
                           'evidence': [{'id': i, 'kind': 'fact'} for i in ids]})
            if kind == 'missing':
                missing.append(f'{pid}: {human(code)}' + (' (required)' if code in req else ' (preferred)'))
        passages = [i for i in its if i['kind'] == 'passage' and set(i.get('tags', [])) & (req | pref)]
        for i in passages[:2]:
            claims.append({'provider_id': pid, 'kind': 'supported', 'evidence_ids': [i['id']],
                           'text': f"Document passage: \"{i['text'][:200]}\"", 'evidence': [{'id': i['id'], 'kind': 'passage',
                                                                                             'chunk_id': i.get('chunk_id')}]})
    return {'summary': LABEL + '.', 'claims': claims, 'missing_information': missing, 'fallback_reason': reason}
