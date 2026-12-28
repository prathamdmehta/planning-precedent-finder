"""The search itself. The terminal script, the API and evaluate.py all use it.

Two modes:
  words    every case containing all the words, best match first
  meaning  the `limit` cases whose descriptions mean something most similar
"""
from statistics import median

from psycopg.rows import dict_row

from model import embed_query

CASES = """
WITH here AS (
    SELECT ST_Transform(ST_SetSRID(ST_MakePoint(%(lng)s, %(lat)s), 4326),
                        2157) AS point
)
SELECT a.id, a.authority, a.app_number, o.outcome, a.description, a.address,
       a.received_date, a.decision_date - a.received_date AS days_to_decision,
       round(ST_Distance(a.geom, here.point))::int AS distance_m,
       ST_Y(ST_Transform(a.geom, 4326)) AS lat,
       ST_X(ST_Transform(a.geom, 4326)) AS lng,
       a.source_url
FROM applications a
CROSS JOIN here
JOIN application_outcomes o ON o.application_id = a.id
{join}
WHERE ST_DWithin(a.geom, here.point, %(metres)s)
  AND a.app_type IS DISTINCT FROM 'EXTENSION OF DURATION'  -- more time, not a new build
  AND o.outcome IN ('granted', 'refused')
"""

BY_WORDS = CASES.format(join="") + """
  AND a.search @@ websearch_to_tsquery('english', %(text)s)
ORDER BY ts_rank(a.search, websearch_to_tsquery('english', %(text)s), 1) DESC,
         ST_Distance(a.geom, here.point), a.id
"""

# <=> is pgvector's cosine distance: smaller means closer in meaning.
BY_MEANING = CASES.format(join="JOIN embeddings e ON e.application_id = a.id") + """
ORDER BY e.vector <=> %(vector)s::vector, a.id
LIMIT %(limit)s
"""


def has_embeddings(conn):
    exists = conn.execute("SELECT to_regclass('embeddings') IS NOT NULL").fetchone()[0]
    return exists and conn.execute("SELECT EXISTS (SELECT FROM embeddings)").fetchone()[0]


def find_similar(conn, text, lat, lng, km, limit, mode="words"):
    """In words mode the counts cover every match, and `cases` the best `limit`.
    In meaning mode the counts and `cases` are both those `limit` cases."""
    params = {"text": text, "lat": lat, "lng": lng, "metres": km * 1000, "limit": limit}
    if mode == "meaning":
        params["vector"] = embed_query(text)
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(BY_MEANING if mode == "meaning" else BY_WORDS, params).fetchall()
    granted = sum(r["outcome"] == "granted" for r in rows)
    days = [r["days_to_decision"] for r in rows if r["days_to_decision"] is not None]
    return {
        "mode": mode,
        "total": len(rows),
        "granted": granted,
        "refused": len(rows) - granted,
        "median_days": round(median(days)) if days else None,
        "cases": rows[:limit],
    }
