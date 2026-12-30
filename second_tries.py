"""Find cases that were refused, then granted later at the same spot.

    uv run second_tries.py

load.py runs this too. The council data doesn't link the two applications, so
this works it out: same council, within 30 metres, applied again within three
years, with a similar address and description. It keeps the first one granted.
"""
import re
from pathlib import Path

from database import connect

METRES = 30
YEARS = 3

CANDIDATES = f"""
SELECT r.id, g.id, r.description, g.description, r.address, g.address
FROM searchable r
JOIN searchable g
  ON g.authority = r.authority
 AND g.outcome = 'granted'
 AND ST_DWithin(r.geom, g.geom, {METRES})
 AND g.received_date > r.decision_date
 AND g.received_date <= r.decision_date + INTERVAL '{YEARS} years'
WHERE r.outcome = 'refused'
ORDER BY r.id, g.received_date, g.id
"""

# Words in nearly every application, so sharing them proves nothing.
COMMON = set("""
    permission planning development existing proposed associated site works work
    consist consists will ancillary including include construction construct with
    from that this and the for all new sought retention full erect erection carry
    applicant intend apply county council together connection same necessary
""".split())
COMMON_IN_ADDRESSES = {"co", "county", "road", "the", "and", "townland", "street"}


def words(text, common, shortest):
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(w) >= shortest and w not in common}


def share_of_smaller(a, b):
    return len(a & b) / max(1, min(len(a), len(b)))


def same_project(refused, granted, refused_address, granted_address):
    """The limits were chosen by reading real pairs. See eval/NOTES.md."""
    a, b = (words(t, COMMON, 3) for t in (refused, granted))
    streets = (words(t, COMMON_IN_ADDRESSES, 2) for t in (refused_address, granted_address))
    return (share_of_smaller(a, b) >= 0.5
            and len(a & b) / max(1, len(a | b)) >= 0.2
            and share_of_smaller(*streets) >= 0.6)


def build(conn):
    """Rebuild the second_tries table. Returns how many were found."""
    pairs = {}
    for refused_id, granted_id, *texts in conn.execute(CANDIDATES):
        if refused_id not in pairs and same_project(*texts):
            pairs[refused_id] = granted_id
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM second_tries")
        with cur.copy("COPY second_tries (refused_id, granted_id) FROM STDIN") as copy:
            for pair in pairs.items():
                copy.write_row(pair)
    return len(pairs)


def main():
    schema = Path(__file__).parent / "db/schema.sql"
    with connect() as conn:
        conn.execute("SET client_min_messages = warning")
        conn.execute(schema.read_text(encoding="utf-8"))
        print(f"{build(conn):,} refused cases were granted on a later try.")


if __name__ == "__main__":
    main()
