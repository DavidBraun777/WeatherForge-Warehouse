"""Create one deterministic, offline HTML document without touching the P4 site."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re

if __package__:
    from . import serving, episode, geography
else:
    import serving, episode, geography

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
REPO = "https://github.com/DavidBraun777/WeatherForge-Warehouse"
P4 = REPO + "/blob/a02c5c56c8fc7031b5d2d9d529c6bf149235de57"
REFERENCE_SHA = "b537df65109e34b5569e0f68cc221f2bea04eb55460f7933e98ab091dafb5849"
MAP_SHA = "dda8860aab600c103d357f95fc4d37ec7ed60d37a045d1b147808362e43695c0"


def read(path):
    return path.read_text(encoding="utf-8")


def pinned(path, digest):
    text = read(path)
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError(f"Unexpected content in {path.name}")
    return json.loads(text)


def read_atlas(path):
    data = serving.validate(json.loads(read(path)))
    reference = pinned(BASE / "data/noaa.json", REFERENCE_SHA)
    # The full independent comparison is a claim in this edition of the UI.
    # A revised source requires investigation, never silent substitution.
    if reference["snapshot_id"] != "noaa_20261119" or data["rows"] != reference["rows"]:
        raise ValueError("Warehouse and independent NOAA aggregates differ")
    return data


def load_data(path):
    evidence = ROOT / "evidence"
    d = evidence / "p3_20261202_01"
    p2 = json.loads(read(evidence / "p2_20261201_01/run-summary.json"))
    summary = json.loads(read(d / "run-summary.json"))
    check, = json.loads(read(d / "report-check.json"))
    failures = ("monthly_difference_rows", "duplicate_serving_key_groups",
                "annual_count_or_rank_differences", "duplicate_annual_key_groups")
    if (check["outcome"] != "PASS" or check["snapshot_id"] != serving.SNAPSHOT
            or check["expected_reported_events"] != check["observed_reported_events"]
            or check["observed_reported_events"] != "809" or any(int(check[k]) for k in failures)):
        raise ValueError("Cannot display a successful reconciliation")
    # Supplement the P4 report checks with the comparisons used in playback.
    cells, = summary["changed_monthly_cells"]
    if (cells["county_fips"], cells["month_number"], cells["hazard"],
            cells["before_events"], cells["after_events"]) != ("27137", 6, "flash flood", 32, 31):
        raise ValueError("Replay no longer describes one St. Louis change")
    expected = {(p, g, n, n, 2 if p == "changed" else 0)
                for p in ("changed", "same_input_rerun", "restored")
                for g, n in (("monthly", 3840), ("annual", 320))}
    comparisons = summary["full_row_comparisons"]
    observed = {(r["phase"], r["serving_output"], r["baseline_rows"], r["observed_rows"],
                 r["differing_row_values"]) for r in comparisons}
    if expected != observed or len(comparisons) != 6:
        raise ValueError("Incomplete replay comparison")
    phases = summary["phases"]
    if [p["phase"] for p in phases] != ["baseline", "same_input_rerun", "changed", "restored"]:
        raise ValueError("Missing or out-of-order replay phase")
    for phase in phases:
        changed = int(phase["phase"] == "changed")
        fields = ("raw_state_value", "annual_raw_rows", "eligible_raw_rows", "selected_month_events",
                  "selected_annual_events", "selected_annual_rank", "observed_reported_events",
                  "expected_reported_events")
        expected = ("55" if changed else "27", 85896, 885 - changed, 32 - changed,
                    32 - changed, 1, 809 - changed, 809 - changed)
        if tuple(phase[k] for k in fields) != expected or any(phase[k] != 0 for k in failures):
            raise ValueError("Replay failed independent checks")
    return dict(atlas=read_atlas(path), counties=pinned(serving.COUNTIES, MAP_SHA),
                facts=p2["acceptance_E"], report=summary["current_report"][0],
                phases=summary["phases"], check=check, base=P4)


def render(path=serving.OUTPUT):
    data = load_data(path)
    data["episode"] = episode.load()
    data["points"] = [geography.project(r["lon"], r["lat"]) for r in data["episode"]["reports"]]
    downloads = ("county_hazard_month.parquet", "county_hazard_rank.parquet", "snapshot_manifest.json")
    data["downloads"] = {name: base64.b64encode((BASE / "data" / name).read_bytes()).decode("ascii")
                         for name in downloads}
    assets = REPO + "/blob/portfolio/warehouse-explorer/portfolio/"
    script = "\n".join(read(BASE / name) for name in ("app.js", "orbit.js", "case.js"))
    notice = read(BASE / "GEOGRAPHY.md").split("```text\n")[1].split("```")[0]
    values = {
        "REPO": REPO + "/tree/portfolio/warehouse-explorer",
        "GEO": REPO + "/blob/portfolio/warehouse-explorer/portfolio/GEOGRAPHY.md",
        "BASE": P4, "LICENSE": notice, "STYLE": read(BASE / "styles.css") + read(BASE / "case.css"),
        "PDF": P4 + "/product/report/WeatherForge_Historical_Report.pdf",
        "APP": script,
        "DIGEST": base64.b64encode(hashlib.sha256(script.encode()).digest()).decode("ascii"),
        "EPISODE": assets + "EPISODE.md",
        "PROJECT": assets + "PLATFORM.md",
        "LAKE": "https://github.com/DavidBraun777/WeatherForge/tree/935018f4c8c96c362072b0f8f8cb339cb60b3aaf",
        "SOURCE": "BigQuery · Published snapshot",
        "FOOTNOTE": "BigQuery · Captured Dec 1, 2026 · Exported Dec 17, 2026",
        "EXPORT": REPO + "/blob/portfolio/warehouse-explorer/sql/13_export_serving.sql",
        "CHECK": REPO + "/blob/portfolio/warehouse-explorer/portfolio/SERVING.md",
        "DATA": json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c"),
    }
    template = read(BASE / "template.html").replace("@@CASE@@", read(BASE / "case.html"))
    return re.sub(r"@@([A-Z]+)@@", lambda m: values[m[1]], template)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the existing HTML without writing")
    args = parser.parse_args()
    html = render()
    dest = BASE / "index.html"
    if args.check:
        if read(dest) != html:
            parser.error("Stale explorer. Run python portfolio/build.py and recheck.")
    else:
        dest.write_text(html, encoding="utf-8", newline="\n")
    print("Verified BigQuery export | Full match with independent NOAA reference")
