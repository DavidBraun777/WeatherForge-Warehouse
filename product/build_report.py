"""Reproduce or verify the fixed P4 edition. No network or cloud account required."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from lxml import html
from pypdf import PdfReader

from build_html import render_html
from build_pdf import COMMIT, HAZARDS, build_pdf

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
P2 = ROOT / "evidence/p2_20261201_01"
P3 = ROOT / "evidence/p3_20261202_01"
INPUTS = (P2 / "run-summary.json", P2 / "acceptance-D-rankings.json",
          P3 / "run-summary.json", P3 / "report-check.json", P3 / "lineage-trace.json")
SNAPSHOT = "p2_20261201_01"
PDF = "WeatherForge_Historical_Report.pdf"
FIELDS = ("snapshot_id", "calendar_year", "county_fips", "county_name",
          "hazard", "reported_events", "county_rank")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8", newline="\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(p2, preview, summary, checks, trace):
    """Reject drift in published data or in the evidence supporting the narrative."""
    capture, = summary["production_capture"]
    report, = summary["current_report"]
    check, = checks
    lineage, = trace
    facts = p2["acceptance_E"]
    require(all(obj["snapshot_id"] == SNAPSHOT for obj in
                (p2["capture"], facts, capture, report, check, lineage)), "Mixed snapshots")
    require(capture["publication_status"] == "published" and
            p2["capture"]["captured_at"].startswith("2026-12-01 "), "Wrong release")
    require((capture["raw_row_count"], facts["eligible_raw_rows"], facts["repeated_event_id_groups"],
             facts["joined_event_rows"], capture["curated_event_count"]) == (85896, 885, 39, 809, 809),
            "Raw or Curated counts changed")
    require([int(lineage[k]) for k in ("eligible_raw_rows", "distinct_raw_events", "curated_event_rows",
             "curated_event_count_sum", "serving_reported_events")] == [885, 809, 809, 809, 809],
            "Broken Raw-to-Serving trace")
    require([report[k] for k in ("represented_counties", "hazards", "months", "monthly_rows",
             "reported_events")] == [80, 4, 12, 3840, 809], "Coverage changed")
    require(check["outcome"] == "PASS" and
            int(check["expected_reported_events"]) == int(check["observed_reported_events"]) == 809 and
            int(check["expected_serving_rows"]) == int(check["observed_serving_rows"]) == 3840 and
            all(int(check[k]) == 0 for k in ("event_difference", "monthly_difference_rows",
                "annual_count_or_rank_differences", "duplicate_serving_key_groups", "duplicate_annual_key_groups")),
            "Independent BigQuery check did not reconcile")

    rows = summary["leading_counties"]
    # P2 used the joined event facts directly. P3 sums monthly Serving counts.
    expected = [dict(r, reported_events=int(r["reported_events"]), county_rank=int(r["county_rank"]),
                     calendar_year=2024) for r in preview]
    require(len(rows) == 24 and rows == expected, "Shortlist differs from Curated result D")
    require(len({(r["hazard"], r["county_fips"]) for r in rows}) == 24 and
            all(r["snapshot_id"] == SNAPSHOT for r in rows), "Duplicate row or wrong capture")
    dropped = []
    for hazard in HAZARDS:
        group = sorted((r for r in rows if r["hazard"] == hazard),
                       key=lambda r: (-r["reported_events"], r["county_fips"]))
        for r in group:
            rank = 1 + sum(other["reported_events"] > r["reported_events"] for other in group)
            require(r["county_rank"] == rank <= 5, "Incorrect competition rank")
        dropped.extend(group[5:])
    require([(r["hazard"], r["county_name"]) for r in dropped] ==
            [("flash flood", "WINONA"), ("tornado", "MOWER"), ("tornado", "ST. LOUIS"),
             ("tornado", "WASECA")], "Five-row comparison changed")
    require([(r["county_name"], r["reported_events"]) for r in rows[:2]] ==
            [("ST. LOUIS", 32), ("ITASCA", 5)], "Revisit the flash flood recommendation")

    target, = summary["test_target"]
    frozen, = summary["replay_input"]
    require(frozen["retained_snapshot_id"] == SNAPSHOT and
            (target["county_fips"], target["hazard"], target["month_number"]) ==
            ("27137", "flash flood", 6), "Replay targets a different group")
    observed = [(p["phase"], p["raw_state_value"], p["selected_month_events"],
                 p["selected_annual_events"], p["selected_annual_rank"], p["observed_reported_events"])
                for p in summary["phases"]]
    require(observed == [("baseline", "27", 32, 32, 1, 809), ("same_input_rerun", "27", 32, 32, 1, 809),
                         ("changed", "55", 31, 31, 1, 808), ("restored", "27", 32, 32, 1, 809)] and
            summary["restored_input"] == [{"differing_raw_row_values": 0}], "Replay evidence changed")
    return dropped


def verify_display(folder, rows, omitted):
    """Read back every data row from the actual delivery formats."""
    require(read(folder / "leading_counties.json") == rows, "JSON mismatch")
    with (folder / "leading_counties.csv").open(encoding="utf-8", newline="") as f:
        require(list(csv.DictReader(f)) == [{k: str(v) for k, v in row.items()} for row in rows],
                "CSV mismatch")
    page = html.fromstring((folder / "index.html").read_text(encoding="utf-8"))
    displayed, marked = [], []
    for panel in page.xpath("//section[@data-hazard]"):
        for tr in panel.xpath(".//tbody/tr"):
            rank, county, count = tr
            hazard = panel.get("data-hazard")
            displayed.append((hazard, rank.text, county.text.strip(), county.findtext("small"),
                              count.text_content().strip()))
            if "beyond-five" in tr.classes:
                marked.append((hazard, county.text.strip()))
    require(displayed == [(r["hazard"], str(r["county_rank"]), r["county_name"].title(),
                           "FIPS " + r["county_fips"], str(r["reported_events"])) for r in rows],
            "HTML table mismatch")
    require(marked == [(r["hazard"], r["county_name"].title()) for r in omitted],
            "HTML comparison highlights the wrong records")
    pdf = PdfReader(folder / PDF)
    require(len(pdf.pages) == 2, "Expected two PDF pages")
    lines = pdf.pages[0].extract_text().splitlines()
    for hazard in HAZARDS:
        group = [r for r in rows if r["hazard"] == hazard]
        start = lines.index(hazard.title()) + 1
        expected = [f"{len(group)} counties", "RANK", "COUNTY", "REPORTED EVENTS"]
        for r in group:
            expected.extend([str(r["county_rank"]), r["county_name"].title(), str(r["reported_events"])])
        require(lines[start:start + len(expected)] == expected, f"PDF mismatch for {hazard}")


def hashes(files, base):
    return {p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(files)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify saved outputs without overwriting")
    args = parser.parse_args()
    data = [read(p) for p in INPUTS]
    omitted = validate(*data)
    summary = data[2]
    rows = summary["leading_counties"]
    destination = BASE / "report"
    if args.check:
        verify_display(destination, rows, omitted)
        manifest = read(destination / "provenance.json")
        require(manifest["source_sha256"] == hashes(INPUTS, ROOT), "Evidence checksum changed")
        paths = [destination / f for f in (PDF, "index.html", "leading_counties.csv", "leading_counties.json")]
        require(manifest["output_sha256"] == hashes(paths, destination), "Output checksum changed")
    else:
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "report"
            folder.mkdir()
            write_json(folder / "leading_counties.json", rows)
            with (folder / "leading_counties.csv").open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
            (folder / "index.html").write_text(render_html(summary), encoding="utf-8", newline="\n")
            build_pdf(Path(temp), summary)
            verify_display(folder, rows, omitted)
            write_json(folder / "provenance.json", {
                "source_commit": COMMIT, "snapshot_id": SNAPSHOT, "event_year": 2024,
                "captured_at": data[0]["capture"]["captured_at"], "published_on": "2026-12-02",
                "annual_source": "P3 leading_counties, reconciled to P2 acceptance D",
                "june_source": "Frozen input replay, baseline phase only",
                "rank_at_most_five": len(rows), "five_rows_per_hazard": len(rows) - len(omitted),
                "omitted_by_row_limit": omitted, "source_sha256": hashes(INPUTS, ROOT),
                "output_sha256": hashes(folder.iterdir(), folder)})
            destination.mkdir(exist_ok=True)
            for path in folder.iterdir():
                (destination / path.name).write_bytes(path.read_bytes())
    print("PASS | 24/24 rows match Curated and Serving across PDF, HTML, CSV and JSON.")
    print("Five rows per hazard would omit " +
          ", ".join(r["county_name"].title() + " (" + r["hazard"] + ")" for r in omitted))


if __name__ == "__main__":
    main()
