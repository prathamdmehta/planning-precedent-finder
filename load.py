"""Load data/kildare.csv into Postgres. Safe to run again: no duplicates.

    python load.py
    python load.py data/meath.csv
"""
import csv
import sys
from pathlib import Path

from database import connect

HERE = Path(__file__).parent
COLUMNS = ["authority", "app_number", "description", "address", "app_type",
           "status", "decision_raw", "decision_norm", "floor_area",
           "received_date", "decision_date", "appeal_decision", "source_url",
           "lat", "lng"]

# Everything arrives as text first; the INSERT below converts the types.
STAGING = ("CREATE TEMP TABLE staging ("
           + ", ".join(f"{c} text" for c in COLUMNS) + ") ON COMMIT DROP")

# DISTINCT ON keeps one row per application. The extra rows differ only in
# their appeal decision, and the appeals table keeps all of those.
UPSERT = """
WITH incoming AS (
    SELECT DISTINCT ON (authority, app_number)
        authority, app_number, description, address, app_type, status,
        decision_raw, decision_norm, floor_area::float8 AS floor_area,
        received_date::date AS received_date,
        decision_date::date AS decision_date, source_url,
        ST_Transform(ST_SetSRID(ST_MakePoint(lng::float8, lat::float8), 4326),
                     2157) AS geom
    FROM staging
    WHERE description IS NOT NULL AND lat IS NOT NULL AND lng IS NOT NULL
    ORDER BY authority, app_number
), saved AS (
    INSERT INTO applications AS a
        (authority, app_number, description, address, app_type, status,
         decision_raw, decision_norm, floor_area, received_date,
         decision_date, source_url, geom)
    SELECT * FROM incoming
    ON CONFLICT (authority, app_number) DO UPDATE SET
        description = EXCLUDED.description, address = EXCLUDED.address,
        app_type = EXCLUDED.app_type, status = EXCLUDED.status,
        decision_raw = EXCLUDED.decision_raw,
        decision_norm = EXCLUDED.decision_norm,
        floor_area = EXCLUDED.floor_area,
        received_date = EXCLUDED.received_date,
        decision_date = EXCLUDED.decision_date,
        source_url = EXCLUDED.source_url, geom = EXCLUDED.geom
    WHERE (a.description, a.address, a.app_type, a.status, a.decision_raw,
           a.decision_norm, a.floor_area, a.received_date, a.decision_date,
           a.source_url, a.geom::text)
       IS DISTINCT FROM
          (EXCLUDED.description, EXCLUDED.address, EXCLUDED.app_type,
           EXCLUDED.status, EXCLUDED.decision_raw, EXCLUDED.decision_norm,
           EXCLUDED.floor_area, EXCLUDED.received_date,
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
INSERT INTO appeals (application_id, decision)
SELECT DISTINCT a.id, s.appeal_decision
FROM staging s JOIN applications a USING (authority, app_number)
WHERE s.appeal_decision IS NOT NULL
"""


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "data/kildare.csv"
    if not path.exists():
        raise SystemExit(f"{path} not found. Run fetch_planning.py first.")

    # One transaction: if anything fails, nothing is half-loaded.
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SET client_min_messages = warning")
        cur.execute((HERE / "db/schema.sql").read_text(encoding="utf-8"))
        cur.execute(STAGING)
        rows = 0
        with path.open(encoding="utf-8-sig", newline="") as handle, \
                cur.copy(f"COPY staging ({', '.join(COLUMNS)}) FROM STDIN") as copy:
            for row in csv.DictReader(handle):
                copy.write_row([row[c] or None for c in COLUMNS])
                rows += 1
        inserted, updated = cur.execute(UPSERT).fetchone()
        cur.execute(CLEAR_APPEALS)
        cur.execute(ADD_APPEALS)
        appeals = cur.rowcount
        total = cur.execute("SELECT count(*) FROM applications").fetchone()[0]

    print(f"Read {rows:,} rows: {inserted:,} new, {updated:,} changed")
    print(f"Appeal results in this file: {appeals:,}")
    print(f"Applications in the database: {total:,}")


if __name__ == "__main__":
    main()
