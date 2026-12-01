"""Index maintenance (run in the api or worker container):

  python -m app.retrieval.index chunks    # rebuild document_chunk rows from service_document
  python -m app.retrieval.index embed     # embed new/changed chunks with the configured model
  python -m app.retrieval.index graph     # rebuild the Neo4j projection and print the parity check
  python -m app.retrieval.index all       # chunks -> embed -> graph
  python -m app.retrieval.index status
Each step is idempotent. Celery task `cargomatch.reindex` runs `all` in the background.
"""
import argparse
import json


def run(action: str) -> dict:
    from app.db.session import engine
    from app.retrieval import store
    out = {}
    if action in ('chunks', 'all'):
        with engine.begin() as c:
            out['chunks'] = store.sync_chunks(c)
    if action in ('embed', 'all'):
        from app.retrieval.embedding import get_embedder
        emb = get_embedder()
        with engine.begin() as c:
            out['embed'] = store.embed_pending(c, emb)
    if action in ('graph', 'all'):
        from app.graph.client import driver
        from app.graph.sync import sync
        with driver() as d:
            out['graph'] = sync(engine, d)
    if action == 'status':
        with engine.connect() as c:
            out['status'] = store.status(c)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=['chunks', 'embed', 'graph', 'all', 'status'])
    print(json.dumps(run(ap.parse_args().action), indent=1, default=str))


if __name__ == '__main__':
    main()
