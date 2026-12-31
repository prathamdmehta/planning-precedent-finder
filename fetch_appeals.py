"""Download the official papers for refused cases that were appealed.

    uv run fetch_appeals.py Kildare --limit 100

The council data has an appeal number for each appealed case. The appeals body
(An Coimisiún Pleanála, once An Bord Pleanála) publishes two papers for each:
    order    the final decision, with its reasons
    report   the inspector's advice, which also quotes the council's reasons

Some orders are scans: photos of paper with no text inside. If Tesseract is
installed, it reads those, and the text is saved as .scan.txt because a scanner can
misread a letter. To install it on Windows: winget install UB-Mannheim.TesseractOCR

Everything is saved in data/appeals, as the PDF and as plain text, so running this
again only fetches what is missing. Its website allows re-use under the Open Data
Licence (CC BY 4.0). The licence doesn't cover personal data and the papers name
people, so the files stay on your computer and are never put on GitHub.
"""
import argparse
import csv
import random
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import urllib.robotparser
from pathlib import Path

import pypdfium2
from pypdf import PdfReader

from cleaning import application_kind, normalise_appeal, normalise_decision
from fetch_planning import API, get_json, to_date, where_clause

SITE = "https://www.pleanala.ie"
PAPERS = {"order": "/anbordpleanala/media/abp/cases/orders/{folder}/d{case}.pdf",
          "report": "/anbordpleanala/media/abp/cases/reports/{folder}/r{case}.pdf"}
WHO = "planning-precedent-finder (github.com/prathamdmehta/planning-precedent-finder)"
TESSERACT = shutil.which("tesseract") or shutil.which(r"C:\Program Files\Tesseract-OCR\tesseract")
TOO_SHORT = 500  # fewer letters than this means the paper is really a picture
PAUSE = 2  # seconds between downloads, to go easy on a public website
COLUMNS = ["authority", "app_number", "case", "council_decision", "appeal_decision",
           "appeal_date", "order_letters", "report_letters"]
FIELDS = ["PlanningAuthority", "ApplicationNumber", "ApplicationType", "Decision",
          "AppealRefNumber", "AppealDecision", "AppealDecisionDate"]


def case_number(ref):
    """The six-digit number inside "ABP-300191-17", "PL09.248123" or "30590319"."""
    text = re.sub(r"\s", "", ref or "")
    match = re.search(r"(?<!\d)(\d{6})(?:\d\d)?(?!\d)", text)
    return match[1] if match else None


def refused_cases(authority):
    """Decided appeals where the council, the appeal, or both said no."""
    where = (f"{where_clause(authority)} AND AppealRefNumber > ' '"
             " AND ReceivedDate >= DATE '2016-01-01'")
    cases, start = {}, 0
    while True:
        page = get_json(API, {"where": where, "outFields": ",".join(FIELDS),
                              "orderByFields": "OBJECTID", "resultOffset": start,
                              "resultRecordCount": 1000, "returnGeometry": "false",
                              "f": "json"})["features"]
        for feature in page:
            row = feature["attributes"]
            case = case_number(row["AppealRefNumber"])
            council = normalise_decision(row["Decision"])
            appeal = normalise_appeal(row["AppealDecision"])
            if (case and appeal in {"granted", "refused", "split"}
                    and "refused" in (council, appeal)
                    and application_kind(row["ApplicationType"], row["Decision"]) == "permission"):
                cases[case] = {
                    "authority": row["PlanningAuthority"].strip(),
                    "app_number": row["ApplicationNumber"].strip(),
                    "case": case, "council_decision": council, "appeal_decision": appeal,
                    "appeal_date": to_date(row["AppealDecisionDate"])}
        if len(page) < 1000:
            return [cases[case] for case in sorted(cases)]
        start += len(page)


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": WHO})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def read_rules():
    """The website's robots.txt says which pages programs should leave alone."""
    rules = urllib.robotparser.RobotFileParser()
    try:
        rules.parse(get(f"{SITE}/robots.txt").decode("utf-8", "replace").splitlines())
    except urllib.error.HTTPError as error:
        if error.code != 404:  # 404 means there are no rules
            raise SystemExit(f"The website refused the request ({error}). Stopping.")
        rules.parse([])
    return rules


def pdf_text(path):
    try:
        return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    except Exception as error:  # a damaged file shouldn't stop the other 99
        print(f"  can't read {path.name}: {error}")
        return ""


def scan_text(path):
    """Read a scanned PDF by turning each page into a picture for Tesseract."""
    pages = []
    with tempfile.TemporaryDirectory() as folder:
        picture = Path(folder) / "page.png"
        pdf = pypdfium2.PdfDocument(path)
        for page in pdf:
            page.render(scale=200 / 72, grayscale=True).to_pil().save(picture)  # 200 dpi
            done = subprocess.run([TESSERACT, str(picture), "-"], capture_output=True,
                                  encoding="utf-8", errors="replace", check=True)
            pages.append(done.stdout)
        pdf.close()
    return "\n".join(pages)


def fetch_paper(case, paper, folder, rules):
    """Return the text. It is empty if the paper is missing or is only a picture."""
    pdf, text = folder / f"{case}_{paper}.pdf", folder / f"{case}_{paper}.txt"
    if not pdf.exists() and not text.exists():
        url = SITE + PAPERS[paper].format(folder=case[:3], case=case)
        if not rules.can_fetch(WHO, url):
            raise SystemExit(f"robots.txt asks programs not to open {url}. Stopping.")
        time.sleep(PAUSE)
        try:
            data = get(url)
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise SystemExit(f"The website said {error} for {url}. Stopping.")
            data = b""
        if data.startswith(b"%PDF"):
            pdf.write_bytes(data)
        else:
            text.write_text("", encoding="utf-8")  # not there, so don't ask again
    if not text.exists():
        text.write_text(pdf_text(pdf), encoding="utf-8")
    words = text.read_text(encoding="utf-8")
    if len(words.strip()) > TOO_SHORT or not pdf.exists():
        return words
    scan = folder / f"{case}_{paper}.scan.txt"
    if not scan.exists() and TESSERACT:
        scan.write_text(scan_text(pdf), encoding="utf-8")
    return scan.read_text(encoding="utf-8") if scan.exists() else words


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("authority", help="start of a council's name, such as Kildare")
    parser.add_argument("--limit", type=int, default=100, help="how many cases (default 100)")
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "data/appeals")
    args = parser.parse_args()

    cases = refused_cases(args.authority)
    print(f"{args.authority}: {len(cases)} refused cases with an appeal decision")
    # A random mix of years. The same seed picks the same cases every time.
    random.Random(1).shuffle(cases)
    cases = cases[:args.limit]
    args.out.mkdir(parents=True, exist_ok=True)
    rules = read_rules()

    for number, row in enumerate(cases, 1):
        for paper in PAPERS:
            row[f"{paper}_letters"] = len(fetch_paper(row["case"], paper, args.out, rules).strip())
        print(f"{number:>4} of {len(cases)}  case {row['case']}  order {row['order_letters']:>6,}"
              f"  report {row['report_letters']:>7,} letters", flush=True)

    if not TESSERACT:
        print("Tesseract isn't installed, so scanned papers were skipped.")

    name = re.sub(r"\W+", "_", args.authority.lower()).strip("_")
    path = args.out / f"{name}.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(cases)

    for paper in PAPERS:
        readable = sum(row[f"{paper}_letters"] > TOO_SHORT for row in cases)
        print(f"{paper}s we can read: {readable} of {len(cases)}")
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
