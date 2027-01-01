"""Copy what the website needs into the online database.

    uv run publish.py

It asks for the online database's address, which contains a password, so it isn't
shown or saved anywhere. Running it again replaces the online copy. The website can't
search while that happens, because two copies wouldn't fit in the free space.

The free online database holds 1 GB, so this sends only cases people can search, and
stores each number in the embeddings in 2 bytes instead of 4. That changes results
very little and halves the biggest table.
"""
import getpass
import os
import sys

import psycopg

from database import connect

LIMIT_MB = 1000

# (table, columns, query on this computer). Cases that are close on the map are stored
# next to each other, so a search nearby reads fewer pages.
TABLES = [
    ("searchable", """
        id bigint PRIMARY KEY, authority text NOT NULL, app_number text NOT NULL,
        description text NOT NULL, address text, outcome text NOT NULL,
        received_date date, decision_date date, source_url text,
        geom geometry(Point, 2157) NOT NULL, search tsvector NOT NULL""",
     """SELECT id, authority, app_number, description, address, outcome,
               received_date, decision_date, source_url, geom, search
        FROM searchable ORDER BY geom"""),
    ("embeddings", "application_id bigint PRIMARY KEY, vector halfvec(384) NOT NULL",
     """SELECT e.application_id, e.vector::halfvec(384)
        FROM embeddings e JOIN searchable s ON s.id = e.application_id ORDER BY s.geom"""),
    ("second_tries", "refused_id bigint PRIMARY KEY, granted_id bigint NOT NULL",
     """SELECT t.refused_id, t.granted_id FROM second_tries t
        JOIN searchable r ON r.id = t.refused_id JOIN searchable g ON g.id = t.granted_id"""),
    ("appeal_papers", """
        application_id bigint PRIMARY KEY, case_number text NOT NULL, outcome text,
        scanned boolean NOT NULL, new_plans boolean NOT NULL, order_url text, report_url text""",
     """SELECT p.application_id, p.case_number, p.outcome, p.scanned, p.new_plans,
               p.order_url, p.report_url
        FROM appeal_papers p JOIN searchable s ON s.id = p.application_id"""),
    ("refusal_reasons", """
        application_id bigint NOT NULL, position int NOT NULL, source text NOT NULL,
        reason text NOT NULL, topics text[] NOT NULL, PRIMARY KEY (application_id, position)""",
     """SELECT r.application_id, r.position, r.source, r.reason, r.topics
        FROM refusal_reasons r JOIN searchable s ON s.id = r.application_id"""),
]


def copy_table(local, online, name, query):
    # Binary, because the same numbers as text would be several times bigger.
    sent = shown = 0
    with local.cursor().copy(f"COPY ({query}) TO STDOUT (FORMAT binary)") as source, \
            online.cursor().copy(f"COPY {name} FROM STDIN (FORMAT binary)") as target:
        for block in source:
            target.write(block)
            sent += len(block)
            if sent - shown > 5_000_000:
                shown = sent
                print(f"\r  {name}: {sent / 1e6:,.0f} MB sent", end="", flush=True)
    rows = online.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
    print(f"\r  {name}: {rows:,} rows, {sent / 1e6:,.1f} MB sent")


def publish(local, online):
    if local.execute("SELECT NOT EXISTS (SELECT FROM searchable) OR NOT EXISTS (SELECT FROM embeddings)").fetchone()[0]:
        raise SystemExit("This computer's database is empty. Nothing was changed online.")
    online.execute("SET client_min_messages = warning")
    for name, _, _ in TABLES:
        online.execute(f"DROP TABLE IF EXISTS {name}")
    with online.transaction():  # so the website never sees half a copy
        online.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        online.execute("CREATE EXTENSION IF NOT EXISTS vector")
        for name, columns, query in TABLES:
            online.execute(f"CREATE TABLE {name} ({columns})")
            copy_table(local, online, name, query)
        print("  Building the search indexes...", flush=True)
        online.execute("CREATE INDEX ON searchable USING gist (geom)")
        online.execute("CREATE INDEX ON searchable USING gin (search)")
        online.execute("CREATE INDEX ON second_tries (granted_id)")
    for name, _, _ in TABLES:
        online.execute(f"ANALYZE {name}")


def main():
    address = os.environ.get("ONLINE_DATABASE_URL") or getpass.getpass(
        "Paste the online database address (it stays hidden), then press Enter: ").strip()
    if not address.startswith(("postgresql://", "postgres://")):
        raise SystemExit("That doesn't look right. It should start with postgresql://")
    if "localhost" in address or "127.0.0.1" in address:
        raise SystemExit("That is the database on this computer. Use the online one.")

    with connect() as local:
        try:
            online = psycopg.connect(address, connect_timeout=30, autocommit=True)
        except psycopg.OperationalError as error:
            raise SystemExit(f"Can't reach the online database: {error}")
        with online:
            publish(local, online)
            size = online.execute("SELECT pg_database_size(current_database())").fetchone()[0] / 1e6
    print(f"\nDone. The online database uses {size:,.0f} MB of {LIMIT_MB:,} MB.")
    if size > LIMIT_MB * 0.9:
        sys.exit("That is close to the free limit.")


if __name__ == "__main__":
    main()
