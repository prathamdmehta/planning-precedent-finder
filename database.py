"""One place that knows where the database is and how to connect to it."""
import os

import psycopg

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://planning:planning@localhost:5433/planning")


def connect():
    """One connection, for the terminal scripts. The API uses a pool instead."""
    try:
        return psycopg.connect(DATABASE_URL, connect_timeout=5)
    except psycopg.OperationalError as exc:
        raise SystemExit(
            f"Can't reach the database: {exc}\n"
            "Is it running? Try: docker compose up -d --build")
