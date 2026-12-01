"""Splits service documents into retrievable passages.

Paragraphs (blank-line separated) are the unit, because curator chunk_tags refer to paragraph indexes.
Paragraphs over MAX_WORDS are windowed (all-MiniLM-L6-v2 truncates around 256 word-pieces) and keep their tags.
Documents without tags (Phase 2 v1 fixtures) become untagged passages.
"""
import hashlib

MAX_WORDS, OVERLAP = 180, 30


def _windows(words):
    if len(words) <= MAX_WORDS:
        return [words]
    step = MAX_WORDS - OVERLAP
    return [words[i:i + MAX_WORDS] for i in range(0, max(1, len(words) - OVERLAP), step)]


def chunk_document(doc: dict) -> list[dict]:
    tags = {t.get('passage'): t for t in (doc.get('chunk_tags') or []) if isinstance(t, dict)}
    paragraphs = [p.strip() for p in doc['text'].split('\n\n') if p.strip()]
    out = []
    for p_index, para in enumerate(paragraphs):
        tag = tags.get(p_index, {})
        for words in _windows(para.split()):
            text = ' '.join(words)
            out.append({
                'chunk_id': f"{doc['document_id']}#c{len(out)}", 'document_id': doc['document_id'],
                'provider_id': doc['provider_id'], 'chunk_index': len(out), 'text': text,
                'capabilities': sorted(tag.get('capabilities', [])), 'cargo': sorted(tag.get('cargo', [])),
                'document_type': doc['document_type'], 'source_id': doc['source_id'], 'data_status': doc['data_status'],
                'observed_at': doc['observed_at'], 'content_hash': hashlib.sha256(text.encode()).hexdigest(),
            })
    return out
