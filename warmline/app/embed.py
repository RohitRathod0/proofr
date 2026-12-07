"""Sentence embeddings with MiniLM on CPU, plus a token-overlap fallback so the app
still ranks when sentence-transformers is not installed (e.g. a slim free host)."""
import logging
import math
import re
from collections import Counter
from functools import lru_cache
from typing import Optional

from app import config

log = logging.getLogger("warmline.embed")
_model = None
_model_failed = False


def _get_model():
    global _model, _model_failed
    if _model is not None or _model_failed or not config.EMBEDDINGS_ENABLED:
        return _model
    try:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(config.EMBEDDING_MODEL, device="cpu")
    except Exception as e:  # noqa: BLE001
        log.warning("Embeddings unavailable, using token overlap: %s", e)
        _model_failed = True
    return _model


def enabled() -> bool:
    return _get_model() is not None


def embed(texts: list[str]) -> Optional[list[list[float]]]:
    model = _get_model()
    if model is None:
        return None
    vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v.tolist() for v in vecs]


@lru_cache(maxsize=2048)
def embed_one(text: str) -> Optional[tuple]:
    out = embed([text])
    return tuple(out[0]) if out else None


def cosine(a, b) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


_STOP = set("a an and the of for to in on with by from at is are as or our your their its that this we you it be".split())


def _tokens(text: str) -> Counter:
    return Counter(t for t in re.findall(r"[a-z0-9+#.]+", text.lower()) if t not in _STOP and len(t) > 1)


def token_similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return cosine([ta[k] for k in set(ta) | set(tb)], [tb[k] for k in set(ta) | set(tb)])


def similarity(text_a: str, text_b: str, vec_b=None) -> float:
    """Cosine similarity; uses MiniLM if available, else token overlap."""
    if enabled():
        va = embed_one(text_a)
        vb = vec_b or embed_one(text_b)
        return cosine(va, vb)
    return token_similarity(text_a, text_b)
