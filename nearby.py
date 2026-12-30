"""Find similar past applications near a point, from the terminal.

    uv run nearby.py "two storey extension"
    uv run nearby.py "one storey extension" --mode words
    uv run nearby.py "attic dormer" --lat 53.2238 --lng -6.6684 --km 3

The default point is Maynooth.
"""
import argparse

from database import connect
from search import find_similar, has_embeddings


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("text")
    parser.add_argument("--lat", type=float, default=53.3813)
    parser.add_argument("--lng", type=float, default=-6.5918)
    parser.add_argument("--km", type=float, default=2)
    parser.add_argument("--mode", choices=["words", "meaning", "both"], default="both")
    parser.add_argument("--show", choices=["all", "refused", "second_try"], default="all",
                        help="second_try: refused, then granted later")
    args = parser.parse_args()

    with connect() as conn:
        if args.mode != "words" and not has_embeddings(conn):
            raise SystemExit("No embeddings yet. Run: uv run embed.py")
        found = find_similar(conn, args.text, args.lat, args.lng, args.km,
                             limit=100 if args.mode == "words" else 30, mode=args.mode,
                             show=args.show)
    if not found["total"]:
        raise SystemExit("No decided applications match. Try other words or a bigger --km.")

    how = "contain the words" if args.mode == "words" else "are the best matches for"
    print(f'{found["total"]} decided applications {how} "{args.text}" within {args.km:g} km')
    print(f'  {found["granted"]} granted, {found["refused"]} refused, '
          f'{found["split"]} split (after any appeal)')
    if found["median_days"] is not None:
        print(f'  median council decision time: {found["median_days"]} days')
    print("\nBest 5:")
    for case in found["cases"][:5]:
        print(f'  [{case["outcome"]}] {case["app_number"]}, {case["distance_m"]:,} m away, '
              f'received {case["received_date"]}')
        print(f'     {case["description"][:110]}')
        print(f'     {case["source_url"]}')
        if case["second_try"]:
            print(f'     GRANTED LATER: {case["second_try"]["description"][:95]}')


if __name__ == "__main__":
    main()
