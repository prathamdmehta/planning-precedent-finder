"""The two AI models. Both run on your own computer, and download on first use.

The embedding model (about 70 MB) turns a text into 384 numbers that capture its
meaning, so thousands of cases can be compared quickly.

The re-ranker (about 90 MB) reads a search and one case together and scores how
well they match. It is slower but more accurate, so it only sees the best few.
"""
from functools import cache

MODEL = "BAAI/bge-small-en-v1.5"
RERANKER = "Xenova/ms-marco-MiniLM-L-6-v2"

# This model was trained with this sentence in front of searches (only searches).
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@cache
def load_model():
    from fastembed import TextEmbedding  # slow to import, so only when needed
    return TextEmbedding(MODEL)


def _as_pgvector(vector):
    return "[" + ",".join(f"{x:.6f}" for x in vector) + "]"


def embed_descriptions(texts):
    return [_as_pgvector(v) for v in load_model().embed(texts, batch_size=32)]


def embed_query(text):
    return _as_pgvector(next(iter(load_model().embed([QUERY_PREFIX + text]))))


@cache
def load_reranker():
    from fastembed.rerank.cross_encoder import TextCrossEncoder
    return TextCrossEncoder(RERANKER)


def rerank_scores(query, texts, longest=600):
    """One score per text: higher is a better match.

    The main work comes first in a description, so the start is enough. Texts of
    similar length go together, because each batch is as slow as its longest text.
    """
    if not texts:
        return []
    texts = [text[:longest] for text in texts]
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    scores = load_reranker().rerank(query, [texts[i] for i in order], batch_size=8)
    by_position = dict(zip(order, scores, strict=True))
    return [float(by_position[i]) for i in range(len(texts))]
