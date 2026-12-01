"""Retrieval evaluation (FR-VEC-06, FR-EVAL-02) over embedded chunks in PostgreSQL.

Relevance comes from curator chunk_tags (a passage tagged with capability C is relevant to a query about C),
i.e. labels written with the synthetic documents, not by a separate annotator. Two settings:
  provider_filtered - the product's use: query about C restricted to one provider that has a C passage
  global            - query about C across all providers; relevant = every passage tagged C
Reports the embedding model used. Numbers from the 'hashing' embedder are a lexical baseline only.

  python -m app.retrieval.evaluate
"""
import json

from sqlalchemy import text

from app.evaluation.ranking_metrics import reciprocal_rank
from app.retrieval import store
from app.retrieval.evidence import CAP_TEXT


def _recall(ranked, relevant, k):
    return sum(c in relevant for c in ranked[:k]) / len(relevant)


def evaluate(engine, embedder) -> dict:
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT chunk_id, provider_id, capabilities FROM document_chunk "
                                 "WHERE embedding_model = :m"), {'m': embedder.name}).mappings().all()
        tagged = {}
        for r in rows:
            for cap in r['capabilities']:
                tagged.setdefault(cap, {}).setdefault(r['provider_id'], set()).add(r['chunk_id'])
        caps = sorted(c for c in CAP_TEXT if c in tagged)
        vecs = dict(zip(caps, embedder.encode([CAP_TEXT[c] for c in caps])))
        per_provider, global_ = [], []
        for cap in caps:
            all_rel = set().union(*tagged[cap].values())
            hits = [h['chunk_id'] for h in store.search(conn, vecs[cap], embedder.name, k=10)]
            rel = {c: 1 for c in all_rel}
            global_.append({'R@10': _recall(hits, all_rel, 10), 'P@5': sum(h in all_rel for h in hits[:5]) / 5,
                            'MRR': reciprocal_rank(hits, rel)})
            for pid, chunk_ids in sorted(tagged[cap].items()):
                hits = [h['chunk_id'] for h in store.search(conn, vecs[cap], embedder.name, k=3, provider_ids=[pid])]
                per_provider.append({'R@1': _recall(hits, chunk_ids, 1), 'R@3': _recall(hits, chunk_ids, 3),
                                     'MRR': reciprocal_rank(hits, {c: 1 for c in chunk_ids})})
    mean = lambda xs, k: round(sum(x[k] for x in xs) / len(xs), 4) if xs else None
    return {'embedding_model': embedder.name, 'chunks': len(rows), 'capability_queries': len(caps),
            'provider_filtered': {'queries': len(per_provider), **{k: mean(per_provider, k) for k in ('R@1', 'R@3', 'MRR')}},
            'global': {'queries': len(global_), **{k: mean(global_, k) for k in ('R@10', 'P@5', 'MRR')}},
            'labels': 'curator chunk_tags of synthetic documents (not independent annotation)',
            'warning': 'lexical hashing baseline, not the semantic model' if embedder.name.startswith('hashing') else None}


def main():
    from app.db.session import engine
    from app.retrieval.embedding import get_embedder
    print(json.dumps(evaluate(engine, get_embedder()), indent=1))


if __name__ == '__main__':
    main()
