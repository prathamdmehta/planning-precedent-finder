"""The search itself. The terminal script, the API and evaluate.py all use it.

Three modes:
  words    every case containing all the words, best match first
  meaning  the `limit` cases whose descriptions are closest in meaning
  both     the `limit` best cases from combining those two rankings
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

# How far down each ranking to look when combining them.
DEPTH = 50


def combine(*rankings):
    """Reciprocal rank fusion: a case scores 1/(60 + its place) in each ranking.

    Cases near the top of either list do well, and cases in both do best. It uses
    places, not raw scores, because the two kinds of score can't be compared.
    60 is the usual constant; it stops first place from counting for too much.
    """
    scores, cases = {}, {}
    for ranking in rankings:
        for place, case in enumerate(ranking, 1):
            scores[case["id"]] = scores.get(case["id"], 0) + 1 / (60 + place)
            cases[case["id"]] = case
    return [cases[id_] for id_ in sorted(scores, key=lambda id_: (-scores[id_], id_))]


def has_embeddings(conn):
    exists = conn.execute("SELECT to_regclass('embeddings') IS NOT NULL").fetchone()[0]
    return exists and conn.execute("SELECT EXISTS (SELECT FROM embeddings)").fetchone()[0]


def find_similar(conn, text, lat, lng, km, limit, mode="both"):
    """In words mode the counts cover every match, and `cases` the best `limit`.
    In the other modes the counts and `cases` are both those `limit` cases."""
    params = {"text": text, "lat": lat, "lng": lng, "metres": km * 1000,
              "limit": limit if mode == "meaning" else DEPTH}
    if mode != "words":
        params["vector"] = embed_query(text)
    with conn.cursor(row_factory=dict_row) as cur:
        if mode != "meaning":
            by_words = cur.execute(BY_WORDS, params).fetchall()
        if mode != "words":
            by_meaning = cur.execute(BY_MEANING, params).fetchall()
    if mode == "words":
        rows = by_words
    elif mode == "meaning":
        rows = by_meaning
    else:
        rows = combine(by_words[:DEPTH], by_meaning)[:limit]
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
