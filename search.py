"""The search itself. The terminal script, the API and evaluate.py all use it.

Four modes:
  words    every case containing all the words, best match first
  meaning  the `limit` cases whose descriptions are closest in meaning
  both     the `limit` best cases from combining those two rankings
  best     like both, but also tried in the council's words, then re-ranked and
           split into close and less similar
"""
from statistics import median

from psycopg.rows import dict_row

from model import embed_query, rerank_scores
from wording import wordings

HERE = "ST_Transform(ST_SetSRID(ST_MakePoint(%(lng)s, %(lat)s), 4326), 2157)"
WORDS = "websearch_to_tsquery('english', %(text)s)"
# Some dates in the data are wrong, so ignore impossible waits.
DAYS = """CASE WHEN c.decision_date - c.received_date BETWEEN 0 AND 3650
               THEN c.decision_date - c.received_date END"""

NEARBY = f"""
WHERE ST_DWithin(c.geom, {HERE}, %(metres)s)
  AND (%(show)s = 'all'
       OR (%(show)s = 'refused' AND c.outcome <> 'granted')
       OR (%(show)s = 'second_try'
           AND (EXISTS (SELECT FROM second_tries t WHERE t.refused_id = c.id)
                OR (c.outcome = 'granted'
                    AND EXISTS (SELECT FROM refusal_reasons r WHERE r.application_id = c.id))))
       OR (%(show)s = 'reasons'
           AND EXISTS (SELECT FROM refusal_reasons r WHERE r.application_id = c.id
                       AND r.source IN ('council', 'final'))))
"""
HAS_WORDS = f"  AND c.search @@ {WORDS}\n"

# Only the ids first. Sorting thousands of long descriptions would be slow.
RANK_BY_WORDS = f"""
SELECT c.id FROM searchable c {NEARBY} {HAS_WORDS}
ORDER BY ts_rank(c.search, {WORDS}, 1) DESC, ST_Distance(c.geom, {HERE}), c.id
LIMIT %(depth)s
"""
# <=> is pgvector's cosine distance: smaller means closer in meaning.
RANK_BY_MEANING = f"""
SELECT c.id FROM searchable c JOIN embeddings e ON e.application_id = c.id {NEARBY}
ORDER BY e.vector <=> %(vector)s::vector, c.id
LIMIT %(depth)s
"""

COUNT_WORDS = f"""
SELECT count(*) AS total,
       count(*) FILTER (WHERE c.outcome = 'granted') AS granted,
       count(*) FILTER (WHERE c.outcome = 'refused') AS refused,
       count(*) FILTER (WHERE c.outcome = 'split')   AS split,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY {DAYS}))::int AS median_days
FROM searchable c {NEARBY} {HAS_WORDS}
"""

DETAILS = f"""
SELECT c.id, c.authority, c.app_number, c.outcome, c.description, c.address,
       c.received_date, {DAYS} AS days_to_decision,
       round(ST_Distance(c.geom, {HERE}))::int AS distance_m,
       ST_Y(ST_Transform(c.geom, 4326)) AS lat,
       ST_X(ST_Transform(c.geom, 4326)) AS lng,
       c.source_url,
       CASE WHEN g.id IS NOT NULL THEN json_build_object(
           'app_number', g.app_number, 'description', g.description,
           'received_date', g.received_date, 'decision_date', g.decision_date,
           'source_url', g.source_url) END AS second_try,
       CASE WHEN p.application_id IS NOT NULL THEN json_build_object(
           'case_number', p.case_number, 'scanned', p.scanned, 'new_plans', p.new_plans,
           'order_url', p.order_url, 'report_url', p.report_url,
           'reasons', (SELECT coalesce(json_agg(json_build_object(
                           'source', r.source, 'reason', r.reason, 'topics', r.topics)
                           ORDER BY r.position), '[]')
                       FROM refusal_reasons r WHERE r.application_id = c.id)) END AS appeal
FROM searchable c
LEFT JOIN second_tries t ON t.refused_id = c.id
LEFT JOIN searchable g ON g.id = t.granted_id
LEFT JOIN appeal_papers p ON p.application_id = c.id
WHERE c.id = ANY(%(ids)s)
ORDER BY array_position(%(ids)s, c.id)
"""

# How far down each ranking to look when combining them.
DEPTH = 50

# Re-ranker scores from here up count as a close match. Chosen with eval/labels.csv.
CLOSE = -4.0


def combine(*rankings):
    """Reciprocal rank fusion: a case scores 1/(60 + its place) in each ranking.

    Cases near the top of either list do well, and cases in both do best. It uses
    places, not raw scores, because the two kinds of score can't be compared.
    60 is the usual constant; it stops first place from counting for too much.
    """
    scores = {}
    for ranking in rankings:
        for place, id_ in enumerate(ranking, 1):
            scores[id_] = scores.get(id_, 0) + 1 / (60 + place)
    return sorted(scores, key=lambda id_: (-scores[id_], id_))


def has_embeddings(conn):
    exists = conn.execute("SELECT to_regclass('embeddings') IS NOT NULL").fetchone()[0]
    return exists and conn.execute("SELECT EXISTS (SELECT FROM embeddings)").fetchone()[0]


def summarise(cases):
    days = [c["days_to_decision"] for c in cases if c["days_to_decision"] is not None]
    counts = {name: sum(c["outcome"] == name for c in cases)
              for name in ("granted", "refused", "split")}
    return {"total": len(cases), **counts, "median_days": round(median(days)) if days else None}


def rerank(cases, found):
    """Score each case against the wordings that found it, and keep the best score."""
    descriptions = {case["id"]: case["description"] for case in cases}
    best = {}
    for wording, ids in found.items():
        scores = rerank_scores(wording, [descriptions[id_] for id_ in ids])
        for id_, score in zip(ids, scores, strict=True):
            best[id_] = max(score, best.get(id_, score))
    for case in cases:
        case["score"] = best[case["id"]]
        case["close"] = case["score"] >= CLOSE
    return sorted(cases, key=lambda case: -case["score"])


def find_similar(conn, text, lat, lng, km, limit, mode="best", show="all"):
    """In words mode the counts cover every match, and `cases` the best `limit`.
    In meaning and both, the counts and `cases` are those `limit` cases. In best,
    the counts cover only the close matches, which come first in `cases`.
    `show` is all, refused (fully or in part), second_try (refused at first, then
    granted on appeal or on a later try), or reasons (we know why it was refused)."""
    params = {"text": text, "lat": lat, "lng": lng, "metres": km * 1000,
              "show": show,
              "depth": max(DEPTH, limit) if mode in ("both", "best") else limit}

    with conn.cursor(row_factory=dict_row) as cur:
        def top_ids(wording):
            values = {**params, "text": wording}
            rankings = []
            if mode != "meaning":
                rankings.append([r["id"] for r in cur.execute(RANK_BY_WORDS, values)])
            if mode != "words":
                values["vector"] = embed_query(wording)
                rankings.append([r["id"] for r in cur.execute(RANK_BY_MEANING, values)])
            return combine(*rankings)[:limit]

        # Each wording gets its own list, so neither pushes out the other's cases.
        found = {wording: top_ids(wording)
                 for wording in (wordings(text) if mode == "best" else [text])}
        ids = list(dict.fromkeys(id_ for list_ in found.values() for id_ in list_))
        cases = cur.execute(DETAILS, {**params, "ids": ids}).fetchall()
        if mode == "words":
            summary = cur.execute(COUNT_WORDS, params).fetchone()

    for case in cases:
        case["score"], case["close"] = None, True
    if mode == "best":
        cases = rerank(cases, found)[:limit]
    if mode != "words":
        summary = summarise([case for case in cases if case["close"]])
    return {"mode": mode, "show": show, **summary, "cases": cases}
