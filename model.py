"""The embedding model: turns text into 384 numbers that capture its meaning.

It runs on your own computer. The first use downloads it (about 70 MB).
"""
from functools import cache

MODEL = "BAAI/bge-small-en-v1.5"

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
