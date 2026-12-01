"""Embedding back-ends behind one interface.

- SentenceTransformerEmbedder: the specified model (sentence-transformers/all-MiniLM-L6-v2, 384-dim, L2-normalised).
  Loaded lazily, once per process. In Docker the weights are downloaded at image build time.
- HashingEmbedder: deterministic feature hashing (word unigrams + bigrams). Test/offline use ONLY. It is a lexical
  baseline, not a semantic model, and its results must never be reported as the system's retrieval quality.
Selected by CARGOMATCH_EMBEDDER = 'sentence-transformers' (default) | 'hashing'. There is no silent fallback.
"""
import hashlib
import math
import os
import re
from functools import lru_cache

DIM = 384


class EmbedderUnavailable(RuntimeError):
    pass


class HashingEmbedder:
    name = 'hashing-384-v1'
    dim = DIM

    def encode(self, texts):
        out = []
        for t in texts:
            words = re.findall(r'[a-z0-9]+', t.lower())
            vec = [0.0] * DIM
            for feat in words + [a + '_' + b for a, b in zip(words, words[1:])]:
                h = int.from_bytes(hashlib.sha256(feat.encode()).digest()[:8], 'big')
                vec[h % DIM] += 1.0 if (h >> 63) & 1 else -1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


class SentenceTransformerEmbedder:
    dim = DIM

    def __init__(self, model_name: str):
        self.name = model_name
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # not installed in this environment
            raise EmbedderUnavailable('sentence-transformers is not installed') from exc
        try:
            self._model = SentenceTransformer(model_name)
        except Exception as exc:  # weights missing / offline
            raise EmbedderUnavailable(f'could not load {model_name}: {type(exc).__name__}') from exc

    def encode(self, texts):
        vecs = self._model.encode(list(texts), batch_size=32, normalize_embeddings=True, show_progress_bar=False)
        return [list(map(float, v)) for v in vecs]


@lru_cache
def get_embedder():
    kind = os.getenv('CARGOMATCH_EMBEDDER', 'sentence-transformers')
    if kind == 'hashing':
        return HashingEmbedder()
    if kind == 'sentence-transformers':
        return SentenceTransformerEmbedder(os.getenv('EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2'))
    raise EmbedderUnavailable(f'unknown CARGOMATCH_EMBEDDER={kind}')


def to_pgvector(vec) -> str:
    return '[' + ','.join(f'{v:.7f}' for v in vec) + ']'
