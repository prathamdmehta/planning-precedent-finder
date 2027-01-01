"""Load the reasons for refusals into the database.

    uv run load_reasons.py

It reads the papers that fetch_appeals.py saved. load.py runs this too.

It also corrects outcomes. When the signed order and the council data disagree about
an appeal, the order is right: of 353 cases in Kildare, 10 were wrong.
"""
import csv
from pathlib import Path

from database import connect
from fetch_appeals import PAPERS, SITE, TOO_SHORT
from reasons import (NEW_PLANS, council_reasons, design_changes, is_about, order_outcome, order_reasons,
                     topics)

HERE = Path(__file__).parent
FOLDER = HERE / "data/appeals"
LONGEST = 1500  # why an appeal allowed something can run to pages; skip those


def read(folder, case, paper):
    """Return (text, whether it was read from a scan)."""
    text = folder / f"{case}_{paper}.txt"
    words = text.read_text(encoding="utf-8") if text.exists() else ""
    scan = folder / f"{case}_{paper}.scan.txt"
    if len(words.strip()) <= TOO_SHORT and scan.exists():
        return scan.read_text(encoding="utf-8"), True
    return words, False


def link(folder, case, paper):
    if (folder / f"{case}_{paper}.pdf").exists():
        return SITE + PAPERS[paper].format(folder=case[:3], case=case)


def read_case(folder, row):
    """Everything the page needs about one appeal, or None if the papers are for
    a different application."""
    case = row["case"]
    order, scanned = read(folder, case, "order")
    report, _ = read(folder, case, "report")
    if not is_about(row["app_number"], order, report):
        return None

    signed = order_outcome(order)
    outcome = signed or row["appeal_decision"]
    reasons = []
    if row["council_decision"] == "refused":
        reasons += [("council", text) for text in council_reasons(report)]
    if outcome == "refused":
        reasons += [("final", text) for text in order_reasons(order)]
    elif outcome == "granted" and row["council_decision"] == "refused":
        reasons += [("change", text) for text in design_changes(order)]
        reasons += [("allowed", text) for text in order_reasons(order) if len(text) <= LONGEST]
    return {"case": case, "outcome": signed, "scanned": scanned,
            "new_plans": outcome == "granted" and bool(NEW_PLANS.search(order)),
            "order_url": link(folder, case, "order"), "report_url": link(folder, case, "report"),
            "reasons": reasons}


def build(conn, folder=FOLDER):
    """Replace what is stored. Returns (cases, cases with reasons, outcomes corrected)."""
    rows = []
    for path in sorted(folder.glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows += csv.DictReader(handle)
    rows.sort(key=lambda row: row["appeal_date"])  # so the latest appeal wins

    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM appeal_papers")  # the reasons go with it
        for row in rows:
            found = cur.execute("SELECT id FROM applications WHERE authority = %s AND app_number = %s",
                                (row["authority"], row["app_number"])).fetchone()
            case = found and read_case(folder, row)
            if not case:
                continue
            id_ = found[0]
            cur.execute("DELETE FROM appeal_papers WHERE application_id = %s", (id_,))
            cur.execute("""
                INSERT INTO appeal_papers (application_id, case_number, outcome, scanned,
                                           new_plans, order_url, report_url)
                VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                        (id_, case["case"], case["outcome"], case["scanned"],
                         case["new_plans"], case["order_url"], case["report_url"]))
            cur.executemany("""
                INSERT INTO refusal_reasons (application_id, position, source, reason, topics)
                VALUES (%s, %s, %s, %s, %s)""",
                            [(id_, position, source, text,
                              topics(text) if source in ("council", "final") else [])
                             for position, (source, text) in enumerate(case["reasons"], 1)])
        corrected = cur.execute("""
            UPDATE applications a SET outcome = p.outcome
            FROM appeal_papers p
            WHERE p.application_id = a.id AND p.outcome <> a.outcome""").rowcount
        return *cur.execute("""
            SELECT count(*), count(*) FILTER (WHERE EXISTS (
                SELECT FROM refusal_reasons r WHERE r.application_id = p.application_id
                AND r.source IN ('council', 'final')))
            FROM appeal_papers p""").fetchone(), corrected


def main():
    from second_tries import build as build_second_tries
    with connect() as conn:
        conn.execute("SET client_min_messages = warning")
        conn.execute((HERE / "db/schema.sql").read_text(encoding="utf-8"))
        cases, with_reasons, corrected = build(conn)
        print(f"{cases:,} appealed cases loaded, {with_reasons:,} with refusal reasons.")
        print(f"{corrected:,} outcomes corrected from the signed order.")
        if corrected:
            build_second_tries(conn)  # it depends on the outcomes


if __name__ == "__main__":
    main()
