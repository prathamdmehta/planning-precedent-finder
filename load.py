"""Load the CSV files into Postgres. Safe to run again: no duplicates.

    uv run load.py                    every CSV in data/
    uv run load.py data/fingal.csv    just this one
"""
import csv
import sys
from pathlib import Path

from cleaning import (application_kind, normalise_appeal, normalise_decision,
                      remove_names)
from database import connect
from load_reasons import build as build_reasons
from second_tries import build as build_second_tries

HERE = Path(__file__).parent
FROM_CSV = ["authority", "app_number", "description", "address", "app_type",
            "status", "decision_raw", "floor_area", "received_date",
            "decision_date", "appeal_decision", "source_url", "lat", "lng"]
# Worked out here, not read from the CSV, so a better cleaning rule only needs
# a reload and never a new download.
WORKED_OUT = ["kind", "decision_norm", "appeal_effect"]
COLUMNS = FROM_CSV + WORKED_OUT

# Everything arrives as text first; the INSERT below converts the types.
STAGING = ("CREATE TEMP TABLE staging ("
           + ", ".join(f"{c} text" for c in COLUMNS) + ") ON COMMIT DROP")

# No use to a search: no number, no description, or a point outside Ireland.
DROP_UNUSABLE = """
DELETE FROM staging
WHERE app_number IS NULL OR description IS NULL OR lat IS NULL OR lng IS NULL
   OR lat::float8 NOT BETWEEN 51 AND 56 OR lng::float8 NOT BETWEEN -11 AND -5
"""

# DISTINCT ON keeps one row per application. Wexford gives a later request for more
# time the same number, so the permission itself comes first, then a decided row,
# then the latest. The appeals table still keeps the appeal results of every row.
UPSERT = """
WITH incoming AS (
    SELECT DISTINCT ON (authority, app_number)
        authority, app_number, description, address, app_type, status, kind,
        decision_raw, decision_norm, floor_area::float8 AS floor_area,
        received_date::date AS received_date,
        decision_date::date AS decision_date, source_url,
        ST_Transform(ST_SetSRID(ST_MakePoint(lng::float8, lat::float8), 4326),
                     2157) AS geom
    FROM staging
    ORDER BY authority, app_number, (kind = 'permission') DESC,
             (decision_norm IN ('granted', 'refused', 'split')) DESC,
             decision_date::date DESC NULLS LAST
), saved AS (
    INSERT INTO applications AS a
        (authority, app_number, description, address, app_type, status, kind,
         decision_raw, decision_norm, floor_area, received_date,
         decision_date, source_url, geom)
    SELECT * FROM incoming
    ON CONFLICT (authority, app_number) DO UPDATE SET
        description = EXCLUDED.description, address = EXCLUDED.address,
        app_type = EXCLUDED.app_type, status = EXCLUDED.status,
        kind = EXCLUDED.kind, decision_raw = EXCLUDED.decision_raw,
        decision_norm = EXCLUDED.decision_norm,
        floor_area = EXCLUDED.floor_area,
        received_date = EXCLUDED.received_date,
        decision_date = EXCLUDED.decision_date,
        source_url = EXCLUDED.source_url, geom = EXCLUDED.geom
    WHERE (a.description, a.address, a.app_type, a.status, a.kind, a.decision_raw,
           a.decision_norm, a.floor_area, a.received_date, a.decision_date,
           a.source_url, a.geom::text)
       IS DISTINCT FROM
          (EXCLUDED.description, EXCLUDED.address, EXCLUDED.app_type,
           EXCLUDED.status, EXCLUDED.kind, EXCLUDED.decision_raw,
           EXCLUDED.decision_norm, EXCLUDED.floor_area, EXCLUDED.received_date,
           EXCLUDED.decision_date, EXCLUDED.source_url, EXCLUDED.geom::text)
    RETURNING (xmax = 0) AS is_new     -- true for an insert, false for an update
)
SELECT count(*) FILTER (WHERE is_new), count(*) FILTER (WHERE NOT is_new)
FROM saved
"""

# Appeals are replaced for the applications in this file, so a corrected
# appeal result doesn't leave the old one behind.
CLEAR_APPEALS = """
DELETE FROM appeals USING applications a, staging s
WHERE appeals.application_id = a.id
  AND a.authority = s.authority AND a.app_number = s.app_number
"""
ADD_APPEALS = """
INSERT INTO appeals (application_id, decision, effect)
SELECT DISTINCT a.id, s.appeal_decision, s.appeal_effect
FROM staging s JOIN applications a USING (authority, app_number)
WHERE s.appeal_decision IS NOT NULL
"""

# An appeal that changed something beats the council's decision. If two appeals
# disagree, we don't guess.
SET_OUTCOMES = """
UPDATE applications a SET outcome = final.outcome
FROM (
    SELECT a.id, CASE count(DISTINCT p.effect)
                     WHEN 0 THEN a.decision_norm
                     WHEN 1 THEN min(p.effect)
                     ELSE 'unclear'
                 END AS outcome
    FROM applications a
    JOIN (SELECT DISTINCT authority, app_number FROM staging) s USING (authority, app_number)
    LEFT JOIN appeals p ON p.application_id = a.id AND p.effect <> 'stands'
    GROUP BY a.id
) final
WHERE final.id = a.id AND a.outcome IS DISTINCT FROM final.outcome
"""


def with_labels(row):
    row["kind"] = application_kind(row["app_type"], row["decision_raw"])
    row["decision_norm"] = normalise_decision(row["decision_raw"])
    row["appeal_effect"] = normalise_appeal(row["appeal_decision"])
    row["description"] = remove_names(row["description"])
    return [row[c] or None for c in COLUMNS]


def load(conn, path):
    # One transaction per file: if anything fails, nothing is half-loaded.
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(STAGING)
        rows = 0
        with path.open(encoding="utf-8-sig", newline="") as handle, \
                cur.copy(f"COPY staging ({', '.join(COLUMNS)}) FROM STDIN") as copy:
            for row in csv.DictReader(handle):
                copy.write_row(with_labels(row))
                rows += 1
        cur.execute(DROP_UNUSABLE)
        skipped = cur.rowcount
        cur.execute("ANALYZE staging")
        inserted, updated = cur.execute(UPSERT).fetchone()
        cur.execute(CLEAR_APPEALS)
        cur.execute(ADD_APPEALS)
        cur.execute(SET_OUTCOMES)
    print(f"{path.name}: {rows:,} rows, {inserted:,} new, {updated:,} changed, "
          f"{skipped:,} skipped as unusable", flush=True)


def main():
    paths = [Path(p) for p in sys.argv[1:]] or sorted((HERE / "data").glob("*.csv"))
    missing = [str(p) for p in paths if not p.exists()]
    if missing or not paths:
        raise SystemExit(f"Not found: {', '.join(missing) or 'any CSV in data/'}. "
                         "Run fetch_planning.py first.")

    with connect() as conn:
        conn.execute("SET client_min_messages = warning")
        conn.execute((HERE / "db/schema.sql").read_text(encoding="utf-8"))
        conn.commit()
        for path in paths:
            load(conn, path)
        conn.commit()
        cases, _, corrected = build_reasons(conn)
        if cases:
            print(f"\n{cases:,} cases have appeal papers. They corrected {corrected:,} outcomes.")
        found = build_second_tries(conn)
        conn.commit()
        print(f"\n{found:,} refused cases were granted on a later try.")
        print("\nCases people can search:")
        for name, total, refused in conn.execute("""
                SELECT authority, count(*), count(*) FILTER (WHERE outcome <> 'granted')
                FROM searchable GROUP BY authority ORDER BY authority"""):
            print(f"  {name:<36}{total:>8,}  ({refused:,} refused or split)")
    with connect() as conn:
        conn.autocommit = True
        # Keeps searches fast. PARALLEL 0 because parallel workers need more shared
        # memory than Docker gives a container by default.
        conn.execute("VACUUM (ANALYZE, PARALLEL 0) applications")


if __name__ == "__main__":
    main()
