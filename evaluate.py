"""Which search mode finds the most useful cases? Find out.

    uv run evaluate.py label   you judge results, one key at a time (y / n)
    uv run evaluate.py score   compares the modes using your answers

Every mode's top 10 is mixed together and shuffled, so you can't tell which mode
found a case. Answers are saved to eval/labels.csv as you go. Stop any time.
"""
import csv
import random
import sys
import textwrap
from pathlib import Path

from database import connect
from search import find_similar, has_embeddings

LABELS = Path(__file__).parent / "eval/labels.csv"
FIELDS = ["query", "authority", "app_number", "relevant"]
MODES = ["words", "meaning", "both", "best"]
TOP = 10
SHOWN = 30  # how many cases the page asks for
KM = 5

MAYNOOTH, NAAS, NEWBRIDGE = (53.3813, -6.5918), (53.2238, -6.6684), (53.1806, -6.7981)

# How people might really type it, not how the council writes it.
QUERIES = {
    "one storey extension": MAYNOOTH,
    "two storey extension": NAAS,
    "kitchen at the back of the house": MAYNOOTH,
    "convert attic to bedroom": NAAS,
    "dormer window": NEWBRIDGE,
    "turn garage into a room": MAYNOOTH,
    "granny flat": NAAS,
    "garden office": MAYNOOTH,
    "wider driveway": NEWBRIDGE,
    "new house in the back garden": NAAS,
    "knock house and rebuild": NAAS,
    "split house into apartments": NEWBRIDGE,
    "side extension over garage": MAYNOOTH,
    "keep a shed built without permission": NAAS,
    "solar panels": NEWBRIDGE,
    "home business": NAAS,
    "creche": MAYNOOTH,
    "takeaway": NEWBRIDGE,
    "horse stables": NAAS,
    "new shop sign": NAAS,
}


def key(query, case):
    return query, case["authority"], case["app_number"]


def top_cases(conn, query, mode):
    lat, lng = QUERIES[query]
    # Ask for as many cases as the page does, since re-ranking depends on it.
    return find_similar(conn, query, lat, lng, KM, SHOWN, mode)["cases"][:TOP]


def read_labels():
    if not LABELS.exists():
        return {}
    with LABELS.open(encoding="utf-8", newline="") as handle:
        return {(r["query"], r["authority"], r["app_number"]): r["relevant"] == "y"
                for r in csv.DictReader(handle)}


def label(conn):
    labels = read_labels()
    LABELS.parent.mkdir(exist_ok=True)
    is_new = not LABELS.exists()
    with LABELS.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        if is_new:
            writer.writerow(FIELDS)
        for number, query in enumerate(QUERIES, 1):
            pool = {key(query, c): c for mode in MODES for c in top_cases(conn, query, mode)}
            todo = [k for k in pool if k not in labels]
            random.shuffle(todo)
            for left, k in zip(range(len(todo), 0, -1), todo):
                print(f'\n[{number}/{len(QUERIES)}, {left} left] Someone wants: "{query}"\n')
                print(textwrap.fill(pool[k]["description"], 90))
                while (answer := input("\nUseful to them? y / n / q to stop: ").strip().lower()) \
                        not in {"y", "n", "q"}:
                    pass
                if answer == "q":
                    return
                writer.writerow([*k, answer])
                handle.flush()
    print("\nAll labelled. Now run: uv run evaluate.py score")


def score(conn):
    labels = read_labels()
    totals, counted = dict.fromkeys(MODES, 0), 0
    print(f"Useful cases in the top {TOP}\n\n{'':<38}" + "".join(f"{mode:>9}" for mode in MODES))
    for query in QUERIES:
        found = {mode: [key(query, c) for c in top_cases(conn, query, mode)] for mode in MODES}
        if any(k not in labels for keys in found.values() for k in keys):
            continue  # only fully labelled searches, or the comparison isn't fair
        hits = {mode: sum(labels[k] for k in keys) for mode, keys in found.items()}
        print(f"{query:<38}" + "".join(f"{hits[mode]:>9}" for mode in MODES))
        counted += 1
        for mode in MODES:
            totals[mode] += hits[mode]
    if not counted:
        raise SystemExit("\nNo search is fully labelled yet. Run: uv run evaluate.py label")
    print(f"\n{f'Average over {counted} searches':<38}"
          + "".join(f"{totals[mode] / counted:>9.1f}" for mode in MODES))

    # What people see: 30 cases, split into close matches and less similar ones.
    shares = {"close matches": [], "all 30 cases": []}
    shown = 0
    for query, (lat, lng) in QUERIES.items():
        cases = [c for c in find_similar(conn, query, lat, lng, KM, SHOWN, "best")["cases"]
                 if key(query, c) in labels]
        close = [c for c in cases if c["close"]]
        shown += len(close)
        for name, group in zip(shares, (close, cases)):
            if group:
                shares[name].append(sum(labels[key(query, c)] for c in group) / len(group))
    print(f"\nShare that is useful (an average of {shown / len(QUERIES):.0f} are close matches)\n")
    for name, values in shares.items():
        print(f"{name:<38}{sum(values) / len(values):>9.0%}")


def main():
    commands = {"label": label, "score": score}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        raise SystemExit(__doc__)
    with connect() as conn:
        if not has_embeddings(conn):
            raise SystemExit("No embeddings yet. Run: uv run embed.py")
        commands[sys.argv[1]](conn)


if __name__ == "__main__":
    main()
