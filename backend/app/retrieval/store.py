"""Chunk synchronisation, embedding and semantic search over pgvector (FR-VEC-01..05)."""
from datetime import datetime, timezone

from sqlalchemy import bindparam, delete, select, text, update
from sqlalchemy.dialects.postgresql import insert

from app.db import data_models as m
from app.db.retrieval_models import document_chunk as dc
from app.retrieval.chunking import chunk_document
from app.retrieval.embedding import to_pgvector

DATA_COLS = ('document_id', 'provider_id', 'chunk_index', 'text', 'capabilities', 'cargo', 'document_type',
             'source_id', 'data_status', 'observed_at', 'content_hash')


def sync_chunks(conn) -> dict:
    """Rebuild chunk rows from service_document. Unchanged chunks keep their embeddings; changed text clears it."""
    desired = {}
    for doc in conn.execute(select(m.document)).mappings():
        for c in chunk_document(dict(doc)):
            desired[c['chunk_id']] = c
    existing = {r['chunk_id']: r for r in conn.execute(select(dc.c.chunk_id, dc.c.content_hash, *[dc.c[k] for k in DATA_COLS
                                                                                                   if k != 'content_hash'])).mappings()}
    stats = {'inserted': 0, 'updated': 0, 'deleted': 0, 'unchanged': 0}
    for cid, c in desired.items():
        old = existing.get(cid)
        if old is None:
            conn.execute(insert(dc).values(chunk_id=cid, **{k: c[k] for k in DATA_COLS}))
            stats['inserted'] += 1
        elif any(old[k] != c[k] for k in DATA_COLS):
            values = {k: c[k] for k in DATA_COLS}
            if old['content_hash'] != c['content_hash']:
                values.update(embedding=None, embedding_model=None, embedded_at=None)
            conn.execute(update(dc).where(dc.c.chunk_id == cid).values(**values))
            stats['updated'] += 1
        else:
            stats['unchanged'] += 1
    gone = set(existing) - set(desired)
    if gone:
        conn.execute(delete(dc).where(dc.c.chunk_id.in_(gone)))
    stats['deleted'] = len(gone)
    return stats


def embed_pending(conn, embedder, batch=64) -> dict:
    """Embeds chunks with no embedding, or one made by a different model (no mixed-model search)."""
    rows = conn.execute(select(dc.c.chunk_id, dc.c.text).where(
        (dc.c.embedding_model.is_(None)) | (dc.c.embedding_model != embedder.name)).order_by(dc.c.chunk_id)).all()
    stmt = text('UPDATE document_chunk SET embedding = CAST(:v AS vector), embedding_model = :m, embedded_at = :t '
                'WHERE chunk_id = :id')
    now = datetime.now(timezone.utc)
    for i in range(0, len(rows), batch):
        part = rows[i:i + batch]
        vecs = embedder.encode([r.text for r in part])
        conn.execute(stmt, [{'v': to_pgvector(v), 'm': embedder.name, 't': now, 'id': r.chunk_id} for r, v in zip(part, vecs)])
    return {'embedded': len(rows), 'model': embedder.name}


def search(conn, query_vec, model: str, k=5, provider_ids=None, document_type=None, capability=None) -> list[dict]:
    """Cosine similarity top-k, filtered by metadata. Parameterised SQL only (NFR-SEC-03)."""
    where = ['embedding IS NOT NULL', 'embedding_model = :model']
    params = {'q': to_pgvector(query_vec), 'model': model, 'k': int(k)}
    if provider_ids:
        where.append('provider_id IN :pids')
        params['pids'] = tuple(provider_ids)
    if document_type:
        where.append('document_type = :dtype')
        params['dtype'] = document_type
    if capability:
        where.append("CAST(capabilities AS jsonb) ? :cap")
        params['cap'] = capability
    sql = text(f"""SELECT chunk_id, document_id, provider_id, chunk_index, text, capabilities, cargo, document_type,
                          source_id, data_status, observed_at, 1 - (embedding <=> CAST(:q AS vector)) AS similarity
                   FROM document_chunk WHERE {' AND '.join(where)}
                   ORDER BY embedding <=> CAST(:q AS vector), chunk_id LIMIT :k""")
    if provider_ids:
        sql = sql.bindparams(bindparam('pids', expanding=True))
        params['pids'] = list(provider_ids)
    return [dict(r) | {'similarity': round(float(r['similarity']), 6)} for r in conn.execute(sql, params).mappings()]


def status(conn) -> dict:
    total = conn.execute(text('SELECT count(*) FROM document_chunk')).scalar_one()
    by_model = dict(conn.execute(text('SELECT coalesce(embedding_model, \'(none)\'), count(*) FROM document_chunk '
                                      'GROUP BY 1')).all())
    return {'chunks': total, 'by_embedding_model': by_model}
