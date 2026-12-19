"""Optional local multilingual similarity. Fuse ranks, not incompatible raw scores."""
from functools import lru_cache
from threading import Lock

from .knowledge import rank

_lock = Lock()


@lru_cache(maxsize=1)
def encoder(model):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(model, device="cpu", trust_remote_code=False)


def hybrid(query, candidates, model="", k=3):
    if not candidates:
        return []
    if not model:
        return rank(query, candidates, k)
    keyword = rank(query, candidates, k=12)
    # Bound local CPU cost. Larger corpora need an indexed embedding store.
    subset = candidates[:180]
    texts = [query] + [x["body"][:820] for x in subset]
    with _lock:
        vectors = encoder(model).encode(texts, normalize_embeddings=True, show_progress_bar=False)
    similarity = vectors[1:] @ vectors[0]
    nearest = sorted(range(len(subset)), key=lambda i: -similarity[i])
    dense = [subset[i] for i in nearest[:12] if similarity[i] >= 0.38]
    scores = {}
    for results in (keyword, dense):
        for place, hit in enumerate(results, 1):
            scores[id(hit)] = scores.get(id(hit), 0) + 1/(60+place)
    matches = [x for x in candidates if id(x) in scores]
    return sorted(matches, key=lambda x: -scores[id(x)])[:k]
