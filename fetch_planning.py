"""Download Irish planning applications and check their quality.

    uv run fetch_planning.py Kildare
    uv run fetch_planning.py Dublin "South Dublin" Fingal "Dun Laoghaire"

Give the start of each council's name. For each one it writes to ./data:
    <council>.csv          cleaned rows
    <council>_report.txt   the quality report that is also printed

Source: National Planning Applications, Department of Housing (data.gov.ie),
licensed CC BY 4.0. Credit the source wherever you show the data.
Applicant names and addresses are never requested, so they are never stored.
"""
import argparse
import csv
import json
import re
import statistics
import time
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cleaning import application_kind, normalise_decision

API = ("https://services.arcgis.com/NzlPQPKn5QF9v2US/arcgis/rest/services/"
       "IrishPlanningApplications/FeatureServer/0/query")

# API field -> our column name
FIELDS = {
    "OBJECTID": "source_id",
    "PlanningAuthority": "authority",
    "ApplicationNumber": "app_number",
    "DevelopmentDescription": "description",
    "DevelopmentAddress": "address",
    "ApplicationType": "app_type",
    "ApplicationStatus": "status",
    "Decision": "decision_raw",
    "FloorArea": "floor_area",
    "NumResidentialUnits": "residential_units",
    "ReceivedDate": "received_date",
    "DecisionDate": "decision_date",
    "FIRequestDate": "fi_request_date",
    "AppealDecision": "appeal_decision",
    "LinkAppDetails": "source_url",
}
DATES = {"received_date", "decision_date", "fi_request_date"}
COLUMNS = [*FIELDS.values(), "kind", "decision_norm", "days_to_decision", "lat", "lng"]
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def get_json(url, params, attempts=4):
    """GET with retries. ArcGIS reports errors inside a 200 response."""
    full = f"{url}?{urllib.parse.urlencode(params)}"
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(full, timeout=60) as response:
                data = json.load(response)
            if "error" in data:
                raise RuntimeError(data["error"])
            return data
        except (OSError, ValueError, RuntimeError) as exc:
            if attempt == attempts:
                raise SystemExit(f"Download failed after {attempts} tries: {exc}")
            time.sleep(2 ** attempt)


def where_clause(authority):
    return "PlanningAuthority LIKE '{}%'".format(authority.replace("'", "''"))


def download(url, authority, page_size):
    """Yield raw features. Each page starts after the last OBJECTID we saw,
    so a row added mid-download can't shift the pages and cause gaps."""
    last_id = -1
    while True:
        page = get_json(url, {
            "where": f"{where_clause(authority)} AND OBJECTID > {last_id}",
            "outFields": ",".join(FIELDS),
            "orderByFields": "OBJECTID ASC",
            "resultRecordCount": page_size,
            "outSR": 4326,  # ordinary latitude / longitude
            "f": "json",
        }).get("features", [])
        if not page:
            return
        yield from page
        last_id = page[-1]["attributes"]["OBJECTID"]


def to_date(ms):
    # Not datetime.fromtimestamp: it fails for pre-1970 dates on Windows.
    return None if ms is None else (EPOCH + timedelta(milliseconds=ms)).date()


def clean(feature):
    row = {ours: feature["attributes"].get(api) for api, ours in FIELDS.items()}
    for key, value in row.items():
        if key in DATES:
            row[key] = to_date(value)
        elif isinstance(value, str):
            row[key] = re.sub(r"\s+", " ", value).strip() or None
    point = feature.get("geometry") or {}
    row["lng"], row["lat"] = point.get("x"), point.get("y")
    row["kind"] = application_kind(row["app_type"], row["decision_raw"])
    row["decision_norm"] = normalise_decision(row["decision_raw"])
    start, end = row["received_date"], row["decision_date"]
    row["days_to_decision"] = (end - start).days if start and end else None
    return row


def report(rows, expected):
    total = len(rows)

    def line(label, n):
        return f"  {label:<34}{n:>8,}  {n / total:6.1%}"

    def on_map(r):  # rough box around Ireland
        return (r["lat"] is not None and r["lng"] is not None
                and 51 < r["lat"] < 56 and -11 < r["lng"] < -5)

    decided = [r for r in rows 
               if r["kind"] == "permission"
               and r["decision_norm"] in {"granted", "refused", "split"}]
    usable = [r for r in decided if r["description"] and on_map(r)]
    keys = Counter((r["authority"], r["app_number"]) for r in rows)
    days = [r["days_to_decision"] for r in decided
            if r["days_to_decision"] is not None]
    good_days = [d for d in days if 0 <= d <= 3650]
    received = [r["received_date"] for r in rows if r["received_date"]]

    out = [f"Rows downloaded: {total:,} (API says {expected:,})", "",
           "Completeness",
           line("has description", sum(bool(r["description"]) for r in rows)),
           line("has location in Ireland", sum(map(on_map, rows))),
           line("permission with a decision", len(decided)),
           line("USABLE (all three)", len(usable)),
           line("has floor area above 0",
                sum((r["floor_area"] or 0) > 0 for r in rows)),
           "", "Decisions"]
    out += [line(k, n) for k, n in
            Counter(r["decision_norm"] for r in rows).most_common()]
    out += ["", "Things to look into",
            line("extra rows sharing an app number",
                 sum(n - 1 for n in keys.values())),
            line("decision before received, or >10 yr",
                 len(days) - len(good_days))]
    others = Counter(r["decision_raw"] for r in rows
                     if r["decision_norm"] == "other")
    if others:
        out.append(f"  unrecognised decisions: {others.most_common(10)}")
    out.append("")
    if received:
        out.append(f"Received dates: {min(received)} to {max(received)}")
    if good_days:
        out.append("Median days to decision: "
                   f"{statistics.median(good_days):.0f}")
    return "\n".join(out)


def fetch(authority, out, url, page_size):
    expected = get_json(url, {"where": where_clause(authority),
                              "returnCountOnly": "true", "f": "json"})["count"]
    if not expected:
        raise SystemExit(f"No applications found for '{authority}'.")
    print(f"\n{authority}: {expected:,} applications to download...", flush=True)

    rows = []
    for feature in download(url, authority, page_size):
        rows.append(clean(feature))
        if len(rows) % 5000 == 0:
            print(f"  {len(rows):,}", flush=True)
    if not rows:
        raise SystemExit("The API returned a count but no rows. Try again later.")

    out.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"\W+", "_", authority.lower()).strip("_")
    csv_path = out / f"{name}.csv"
    # utf-8-sig so Excel shows Irish fadas correctly
    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    text = report(rows, expected)
    (out / f"{name}_report.txt").write_text(text, encoding="utf-8")
    print(f"\n{text}\n\nSaved {csv_path}")
    if len(rows) != expected:
        print("WARNING: row count differs from the API's count. Run it again.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("authorities", nargs="+", metavar="council",
                        help="start of a council's name, such as Kildare")
    parser.add_argument("--out", default=Path(__file__).parent / "data", type=Path)
    parser.add_argument("--page-size", default=1000, type=int)
    parser.add_argument("--url", default=API, help=argparse.SUPPRESS)
    args = parser.parse_args()
    for authority in args.authorities:
        fetch(authority, args.out, args.url, args.page_size)


if __name__ == "__main__":
    main()
