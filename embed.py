"""Give every application an embedding, so it can be searched by meaning.

    uv run embed.py

Only does applications that are new or whose description changed. You can stop
it with Ctrl+C and run it again: it carries on where it left off.
"""
import time
from pathlib import Path

from database import connect
from model import MODEL, embed_descriptions

CHUNK = 512

TODO = """
FROM applications a
LEFT JOIN embeddings e ON e.application_id = a.id
WHERE e.application_id IS NULL
   OR e.model <> %(model)s
   OR e.description_hash <> md5(a.description)
"""
SAVE = """
INSERT INTO embeddings (application_id, model, description_hash, vector)
VALUES (%s, %s, md5(%s), %s)
ON CONFLICT (application_id) DO UPDATE SET
    model = EXCLUDED.model,
    description_hash = EXCLUDED.description_hash,
    vector = EXCLUDED.vector
"""


def main():
    schema = Path(__file__).parent / "db/embeddings.sql"
    with connect() as conn:
        conn.execute("SET client_min_messages = warning")
        conn.execute(schema.read_text(encoding="utf-8"))
        conn.commit()

        total = conn.execute("SELECT count(*) " + TODO, {"model": MODEL}).fetchone()[0]
        if not total:
            print("Everything already has an embedding.")
            return
        print(f"{total:,} descriptions to embed with {MODEL}")

        done, started = 0, time.monotonic()
        while rows := conn.execute(
                f"SELECT a.id, a.description {TODO} ORDER BY a.id LIMIT {CHUNK}",
                {"model": MODEL}).fetchall():
            # Texts of similar length together: less padding, so it runs faster.
            rows.sort(key=lambda row: len(row[1]))
            vectors = embed_descriptions([text for _, text in rows])
            with conn.cursor() as cur:
                cur.executemany(SAVE, [(id_, MODEL, text, vector) for (id_, text), vector
                                       in zip(rows, vectors, strict=True)])
            conn.commit()  # each chunk is safe once saved
            done += len(rows)
            minutes = (time.monotonic() - started) / done * (total - done) / 60
            print(f"  {done:,} of {total:,}, about {minutes:.0f} min left", flush=True)
    print("Done.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped. Run it again to carry on.")
