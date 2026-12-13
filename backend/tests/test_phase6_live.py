"""Opt-in Phase 6 integration tests.
  CARGOMATCH_LIVE_TESTS=1    - API + PostgreSQL with a scripted fake LLM (grounded, hallucinating, invalid, unavailable)
  CARGOMATCH_GEMINI_TESTS=1  - one real Gemini call (needs GEMINI_API_KEY and GEMINI_MODEL; costs a request)"""
import json
import os

import pytest

live = pytest.mark.skipif(os.getenv('CARGOMATCH_LIVE_TESTS') != '1', reason='requires migrated local database')
gemini = pytest.mark.skipif(os.getenv('CARGOMATCH_GEMINI_TESTS') != '1', reason='requires Gemini key, model and network')

TEXT = ('Move 2 servers from Guindy to Adyar. Each weighs 25 kg. 60 x 45 x 20 cm. '
        'Shock protection required and anti-static packing preferred.')


@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.retrieval import embedding
    embedding.get_embedder.cache_clear()
    monkeypatch.setenv('CARGOMATCH_EMBEDDER', 'hashing')
    with TestClient(app) as c:
        yield c
    embedding.get_embedder.cache_clear()


def make_run(c):
    sid = c.post('/api/v1/shipments', json={'text': TEXT}).json()['shipment_id']
    run = c.post('/api/v1/providers/recommendations', json={'shipment_id': sid}).json()
    top = [e['provider_id'] for e in run['eligible'][:2]]
    if len(top) < 2:
        pytest.skip('requires two published providers eligible for this shipment')
    return run, top


def use_llm(monkeypatch, responder):
    from app.llm import factory
    from app.llm.fake import FakeLLM
    fake = FakeLLM(responder)
    monkeypatch.setattr(factory, 'get_llm', lambda: fake)
    return fake


def first_fact(prompt, pid, code):
    for line in prompt.splitlines():
        if f'provider={pid} kind=fact' in line and code in line:
            return line[1:line.index(']')]
    raise AssertionError('fact not in prompt')


@live
def test_grounded_explanation_persisted_and_ranking_unchanged(client, monkeypatch):
    run, top = make_run(client)

    def respond(system, prompt):
        e = first_fact(prompt, top[0], 'SHOCK_PROTECTION')
        return json.dumps({'summary': 'Evidence for the selected providers.', 'missing_information': [],
                           'claims': [{'provider_id': top[0], 'text': 'Shock protection is documented.',
                                       'evidence_ids': [e], 'kind': 'supported'}]})
    fake = use_llm(monkeypatch, respond)
    r = client.post('/api/v1/graphrag/explain', json={'run_id': run['run_id'], 'provider_ids': top})
    b = r.json()
    assert r.status_code == 201 and b['status'] == 'grounded' and 'model' not in b
    assert b['claims'][0]['evidence'][0]['source_id']
    assert 'ONLY the evidence' in fake.calls[0]['system']
    again = client.get(f"/api/v1/explanations/{b['explanation_id']}").json()
    assert again['claims'] == b['claims']
    assert client.get(f"/api/v1/recommendations/{run['run_id']}").json()['eligible'] == run['eligible']


@live
def test_hallucinations_are_removed(client, monkeypatch):
    run, top = make_run(client)

    def respond(system, prompt):
        e = first_fact(prompt, top[0], 'SHOCK_PROTECTION')
        other = first_fact(prompt, top[1], 'SHOCK_PROTECTION')
        claims = [{'provider_id': top[0], 'text': 'Shock protection is documented.', 'evidence_ids': [e], 'kind': 'supported'},
                  {'provider_id': top[0], 'text': 'Fully insured and certified.', 'evidence_ids': [e], 'kind': 'supported'},
                  {'provider_id': top[0], 'text': 'Has climate control.', 'evidence_ids': ['E999'], 'kind': 'supported'},
                  {'provider_id': top[0], 'text': 'Shock protection noted.', 'evidence_ids': [other], 'kind': 'supported'},
                  {'provider_id': top[1], 'text': 'Better than the other one.', 'evidence_ids': [other], 'kind': 'supported'}]
        return json.dumps({'summary': 'ok', 'claims': claims, 'missing_information': []})
    use_llm(monkeypatch, respond)
    b = client.post('/api/v1/graphrag/explain', json={'run_id': run['run_id'], 'provider_ids': top,
                                                     'mode': 'compare'}).json()
    assert b['status'] == 'partially_grounded'
    assert [c['text'] for c in b['claims']] == ['Shock protection is documented.']
    codes = {i['code'].split(':')[0] for i in b['validation']['issues']}
    assert {'BANNED_TERM', 'INVALID_CITATION', 'UNSUPPORTED_CLAIM', 'RANKING_LANGUAGE'} <= codes


@live
@pytest.mark.parametrize('behaviour', ['invalid', 'unavailable'])
def test_fallback_when_llm_fails(client, monkeypatch, behaviour):
    from app.llm.base import LLMUnavailable
    run, top = make_run(client)

    def respond(system, prompt):
        if behaviour == 'unavailable':
            raise LLMUnavailable('timeout')
        return 'not json'
    use_llm(monkeypatch, respond)
    b = client.post('/api/v1/graphrag/explain', json={'run_id': run['run_id'], 'provider_ids': top}).json()
    assert b['status'] == 'fallback' and b['label'] == 'Evidence summary'
    assert b['claims'] and all(set(c['evidence_ids']) <= {i['id'] for i in b['evidence']} for c in b['claims'])


@live
def test_potential_match_reuses_grounded_explanation_and_keeps_fallback_citations(client, monkeypatch):
    from app.llm.base import LLMUnavailable

    text = 'Move 1 guitar from Chennai to Bengaluru. Each weighs 8 kg. 100 x 40 x 15 cm. Protective packing required.'
    shipment_id = client.post('/api/v1/shipments', json={'text': text}).json()['shipment_id']
    run = client.post('/api/v1/providers/recommendations', json={'shipment_id': shipment_id}).json()
    provider_id = run['unconfirmed'][0]['provider_id']
    payload = {'run_id': run['run_id'], 'provider_ids': [provider_id]}

    def respond(system, prompt):
        if len(fake.calls) == 2:
            citation = first_fact(prompt, provider_id, 'PROTECTIVE_PACKING')
            return json.dumps({'summary': 'Evidence for this shipment.', 'missing_information': [],
                               'claims': [{'provider_id': provider_id, 'text': 'Protective packing is documented.',
                                           'evidence_ids': [citation], 'kind': 'supported'}]})
        raise LLMUnavailable('Gemini call failed: ServerError 503')

    fake = use_llm(monkeypatch, respond)
    unavailable = client.post('/api/v1/graphrag/explain', json=payload).json()
    assert unavailable['status'] == 'fallback'
    assert any(claim['evidence_ids'] for claim in unavailable['claims'])
    grounded = client.post('/api/v1/graphrag/explain', json=payload).json()
    assert grounded['status'] == 'grounded'
    cached = client.post('/api/v1/graphrag/explain', json=payload).json()
    assert cached == grounded and len(fake.calls) == 2
    follow_up = client.post('/api/v1/graphrag/explain', json={**payload, 'question': 'Is packing documented?'}).json()
    assert follow_up['status'] == 'fallback' and len(fake.calls) == 3
    assert any(claim['evidence_ids'] for claim in follow_up['claims'])


@live
def test_errors(client):
    run, top = make_run(client)
    post = lambda body: client.post('/api/v1/graphrag/explain', json=body)
    assert post({'run_id': 'missing', 'provider_ids': top}).status_code == 404
    assert post({'run_id': run['run_id'], 'provider_ids': ['PRV-S-9999']}).json()['error']['code'] == 'PROVIDER_NOT_IN_RUN'
    assert post({'run_id': run['run_id'], 'provider_ids': top[:1], 'mode': 'compare'}).status_code == 422
    assert post({'run_id': run['run_id'], 'provider_ids': ['a', 'b', 'c', 'd']}).status_code == 422
    assert client.get('/api/v1/explanations/missing').status_code == 404


@live
@gemini
def test_real_gemini_output_passes_validator(client):
    run, top = make_run(client)
    b = client.post('/api/v1/graphrag/explain', json={'run_id': run['run_id'], 'provider_ids': top}).json()
    print(json.dumps({k: b[k] for k in ('status', 'latency_ms', 'validation')}, indent=1))
    assert b['status'] in ('grounded', 'partially_grounded'), b['validation']
