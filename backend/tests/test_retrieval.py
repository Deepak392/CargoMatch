"""Phase 5 unit tests: chunking, embedder contract, graph corroboration signal, HYBRID ranking, dataset v2,
rubric-label cross-check, and static checks of the graph sync statements. No Neo4j or model download needed."""
import importlib.util
import json
import math
from datetime import date
from pathlib import Path

import pytest

from app.graph.signals import collect, corroboration_from_chunks
from app.graph.sync import STATEMENTS, read_postgres  # noqa: F401 (import check)
from app.recommendation.model import Context
from app.recommendation.offline import chunks, graph_equivalent, load
from app.recommendation.ranking import rank
from app.retrieval.chunking import MAX_WORDS, OVERLAP, chunk_document
from app.retrieval.embedding import DIM, HashingEmbedder, to_pgvector
from tests.test_recommendation import provider, ship

ROOT = Path(__file__).resolve().parents[2] / 'data'
if not ROOT.exists():
    ROOT = Path('/app/data')
AS_OF = date(2026, 12, 1)


def doc(text, tags=()):
    return {'document_id': 'DOC-S-9001-01', 'provider_id': 'PRV-S-9001', 'document_type': 'service_description',
            'text': text, 'chunk_tags': list(tags), 'source_id': 'SRC-SYN-001', 'data_status': 'synthetic',
            'observed_at': '2026-11-28'}


# ---------- chunking ----------
def test_paragraphs_become_tagged_chunks():
    cs = chunk_document(doc('Intro.\n\nWe wrap items.\n\nWe move servers.',
                            [{'passage': 1, 'capabilities': ['PROTECTIVE_PACKING'], 'cargo': []},
                             {'passage': 2, 'capabilities': [], 'cargo': ['SERVER']}]))
    assert [c['chunk_id'] for c in cs] == ['DOC-S-9001-01#c0', 'DOC-S-9001-01#c1', 'DOC-S-9001-01#c2']
    assert cs[1]['capabilities'] == ['PROTECTIVE_PACKING'] and cs[2]['cargo'] == ['SERVER'] and cs[0]['capabilities'] == []


def test_long_paragraph_is_windowed_and_keeps_tags():
    words = ' '.join(f'w{i}' for i in range(400))
    cs = chunk_document(doc(words, [{'passage': 0, 'capabilities': ['CRATING'], 'cargo': []}]))
    assert len(cs) > 1 and all(len(c['text'].split()) <= MAX_WORDS for c in cs)
    assert all(c['capabilities'] == ['CRATING'] for c in cs)
    first, second = cs[0]['text'].split(), cs[1]['text'].split()
    assert first[-OVERLAP:] == second[:OVERLAP]                      # overlap preserved
    assert set(' '.join(c['text'] for c in cs).split()) == set(words.split())  # nothing lost


def test_untagged_v1_document_is_one_untagged_chunk():
    cs = chunk_document(doc('Synthetic scenario 0001: fictional test facts only.'))
    assert len(cs) == 1 and cs[0]['capabilities'] == [] and cs[0]['cargo'] == []


def test_chunk_ids_are_stable():
    d = doc('A.\n\nB.')
    assert chunk_document(d) == chunk_document(d)


# ---------- embedder contract ----------
def test_hashing_embedder_contract():
    e = HashingEmbedder()
    a, b, c = e.encode(['anti-static bags', 'anti-static bags', 'wooden crates'])
    assert len(a) == DIM and a == b and a != c
    assert abs(math.sqrt(sum(x * x for x in a)) - 1) < 1e-9
    assert to_pgvector([0.5, -0.25]) == '[0.5000000,-0.2500000]'


def test_no_silent_embedder_fallback(monkeypatch):
    from app.retrieval import embedding
    embedding.get_embedder.cache_clear()
    monkeypatch.setenv('CARGOMATCH_EMBEDDER', 'nonsense')
    with pytest.raises(embedding.EmbedderUnavailable):
        embedding.get_embedder()
    embedding.get_embedder.cache_clear()


# ---------- graph corroboration signal ----------
def test_collect_groups_and_dedupes():
    got = collect([('P', 'c1', 'CRATING', None), ('P', 'c1', 'CRATING', None), ('P', 'c2', None, 'SERVER')])
    assert got == {'P': {'capabilities': {'CRATING': ['c1']}, 'cargo': {'SERVER': ['c2']}}}


def test_offline_equivalent_matches_tags():
    g = graph_equivalent(ROOT)
    for c in chunks(ROOT):
        for cap in c['capabilities']:
            assert c['chunk_id'] in g[c['provider_id']]['capabilities'][cap]


def test_hybrid_uses_graph_and_b1_does_not():
    corroborated = provider('PRV-S-9002', caps={'SHOCK_PROTECTION': 'yes'})
    listed_only = provider('PRV-S-9001', caps={'SHOCK_PROTECTION': 'yes'})
    graph = {'PRV-S-9002': {'capabilities': {'SHOCK_PROTECTION': ['DOC-S-9002-01#c1']}, 'cargo': {}}}
    s = ship(required_capabilities=('SHOCK_PROTECTION',))
    ctx = Context(AS_OF, load(ROOT)[1], graph=graph)
    hybrid = rank([listed_only, corroborated], s, ctx, 'HYBRID')
    b1 = rank([listed_only, corroborated], s, ctx, 'B1')
    assert [e['provider_id'] for e in hybrid['eligible']] == ['PRV-S-9002', 'PRV-S-9001']
    assert [e['provider_id'] for e in b1['eligible']] == ['PRV-S-9001', 'PRV-S-9002']  # tie -> provider_id
    assert hybrid['degraded'] == []
    detail = hybrid['eligible'][0]['factors']['graph_corroboration']['detail']
    assert detail['corroborated'] == {'SHOCK_PROTECTION': ['DOC-S-9002-01#c1']}


def test_graph_unavailable_degrades_only_that_factor():
    s = ship()
    r = rank([provider()], s, Context(AS_OF, load(ROOT)[1], graph=None), 'HYBRID')
    assert r['degraded'] == ['graph_corroboration'] and r['eligible']


def test_graph_signal_never_affects_eligibility():
    providers, zones, _ = load(ROOT)
    s = ship(cargo_category='SERVER', pickup_locality_id='guindy', destination_locality_id='adyar',
             required_capabilities=('SHOCK_PROTECTION',))
    with_g = rank(providers, s, Context(AS_OF, zones, graph=graph_equivalent(ROOT)))
    without = rank(providers, s, Context(AS_OF, zones, graph=None))
    for key in ('eligible', 'unconfirmed', 'excluded'):
        assert {e['provider_id'] for e in with_g[key]} == {e['provider_id'] for e in without[key]}


# ---------- graph sync statements (static; Neo4j-run checks are in test_graph_live.py) ----------
DATA_KEYS = {'cargo_class', 'capability', 'source', 'zone', 'locality', 'guidance', 'provider', 'provider_source',
             'cargo', 'cap', 'area', 'vehicle', 'document', 'chunk'}


def test_sync_statements_reference_known_data_and_are_parameterised():
    assert {k for _, k in STATEMENTS if k} <= DATA_KEYS
    for cypher, key in STATEMENTS:
        assert ('$rows' in cypher) == (key is not None)
        assert "'" not in cypher.replace("'zone'", '').replace("'locality'", '')  # no inlined values


# ---------- synthetic dataset v2 ----------
GEN = Path(__file__).resolve().parents[2] / 'scripts' / 'generate_data_v2.py'


@pytest.mark.skipif(not GEN.exists(), reason='generator not mounted in this container')
def test_v2_files_match_generator():
    spec = importlib.util.spec_from_file_location('gen_v2', GEN)
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    import random
    ref = json.loads((ROOT / 'reference/taxonomy.json').read_text())
    by_zone = {}
    for loc in ref['locality']:
        by_zone.setdefault(loc['zone_id'], []).append(loc['locality_id'])
    rng = random.Random(gen.SEED)
    for i in range(31, 91):
        rec, _ = gen.build(i, rng, {z: sorted(v) for z, v in by_zone.items()})
        assert json.loads((ROOT / f'synthetic/providers/PRV-S-{i:04d}.json').read_text()) == rec


def test_v2_records_are_unmistakably_synthetic():
    for i in range(31, 91):
        r = json.loads((ROOT / f'synthetic/providers/PRV-S-{i:04d}.json').read_text())
        assert r['name'].startswith('Synthetic Carrier ') and r['data_status'] == 'synthetic'
        assert 'fictional' in r['documents'][0]['text'] and not r.get('contact')


# ---------- relevance labels cross-check ----------
def test_rubric_labels_agree_with_engine_eligibility():
    """Two independent implementations (rubric_labeller vs eligibility) must agree on who is relevant at all."""
    from app.recommendation.evaluate import AS_OF as EVAL_DATE, queries
    judg = json.loads((ROOT / 'evaluation/relevance_judgments_v1.json').read_text())['judgments']
    providers, zones, _ = load(ROOT)
    ctx = Context(EVAL_DATE, zones)
    for qid, _, s in queries(ROOT):
        eligible = {e['provider_id'] for e in rank(providers, s, ctx)['eligible']}
        assert eligible == {p for p, g in judg[qid].items() if g > 0}, qid


def test_labels_file_states_its_provenance():
    meta = json.loads((ROOT / 'evaluation/relevance_judgments_v1.json').read_text())
    assert meta['labeller'].startswith('Claude') and 'not judgement-independent' in meta['independent_of_ranker']
