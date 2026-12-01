"""Standard ranking metrics over graded relevance (0 = not relevant, 1 = relevant, 2 = highly relevant).
'Relevant' for binary metrics means grade >= 1."""
import math


def precision_at_k(ranked, rel, k):
    top = ranked[:k]
    return sum(rel.get(p, 0) >= 1 for p in top) / k if k else 0.0


def recall_at_k(ranked, rel, k):
    total = sum(g >= 1 for g in rel.values())
    return sum(rel.get(p, 0) >= 1 for p in ranked[:k]) / total if total else None


def dcg(grades):
    return sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(grades))


def ndcg_at_k(ranked, rel, k):
    ideal = dcg(sorted(rel.values(), reverse=True)[:k])
    return dcg([rel.get(p, 0) for p in ranked[:k]]) / ideal if ideal else None


def reciprocal_rank(ranked, rel):
    return next((1 / i for i, p in enumerate(ranked, start=1) if rel.get(p, 0) >= 1), 0.0)


def hit_at_k(ranked, rel, k):
    return float(any(rel.get(p, 0) >= 1 for p in ranked[:k]))


def summarise(per_query: list[dict]) -> dict:
    """Mean of each metric over queries where it is defined (None = undefined, e.g. no relevant providers)."""
    keys = sorted({k for q in per_query for k in q})
    out = {}
    for k in keys:
        vals = [q[k] for q in per_query if q.get(k) is not None]
        out[k] = round(sum(vals) / len(vals), 4) if vals else None
    out['queries'] = len(per_query)
    return out
