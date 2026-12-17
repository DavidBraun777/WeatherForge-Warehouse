"""Export and verify the complete, published December 2026 WeatherForge capture."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
SQL = HERE.parent / "sql/13_export_serving.sql"
EVIDENCE = HERE.parent / "evidence/p3_20261202_01/run-summary.json"
OUTPUT = HERE / "data/serving.json"
COUNTIES = HERE / "data/counties.json"
SNAPSHOT = "p2_20261201_01"
YEAR = 2024
HAZARDS = ("flash flood", "hail", "thunderstorm wind", "tornado")
EXPORT_FIELDS = {"snapshot_id", "calendar_year", "county_fips", "county_name", "hazard",
                 "month_number", "month_events", "annual_events", "county_rank", "raw_events"}
GROUP_FIELDS = {"county_fips", "county_name", "hazard", "months", "reported_events", "county_rank"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    """The CLI and console may return INT64 as a decimal string."""
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        value = int(value)
    require(type(value) is int and value >= 0, "Expected a nonnegative integer")
    return value


def order(row):
    return row["hazard"], row["county_rank"], row["county_fips"]


def provenance(rows):
    # Hash the canonical group order, independent of CLI/console output order.
    encoded = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    return {"sql_sha256": hashlib.sha256(SQL.read_text(encoding="utf-8").encode()).hexdigest(),
            "rows_sha256": hashlib.sha256(encoded).hexdigest()}


def county(row):
    fips, name = row["county_fips"], row["county_name"]
    require(isinstance(fips, str) and re.fullmatch(r"27[0-9]{3}", fips)
            and 27001 <= int(fips) <= 27173 and int(fips) % 2 == 1, "Bad Minnesota county FIPS")
    require(isinstance(name, str) and re.fullmatch(r"[A-Z][A-Z .'-]{0,49}", name)
            and name.strip() == name, "Bad county label")
    require(row["hazard"] in HAZARDS, "Unknown hazard")
    return fips, row["hazard"]


def validate(document):
    """Fail closed on incomplete or inconsistent data, including in the offline build."""
    require(isinstance(document, dict) and set(document) ==
            {"snapshot_id", "calendar_year", "rows", "provenance"}, "Unexpected document fields")
    require(document["snapshot_id"] == SNAPSHOT and type(document["calendar_year"]) is int
            and document["calendar_year"] == YEAR, "Wrong snapshot or year")
    validate_rows(document["rows"])
    require(document["provenance"] == provenance(document["rows"]), "SQL or data checksum mismatch")
    return document


def validate_rows(rows):
    """Shared geographic, grain and metric checks, independent of data provenance."""
    require(isinstance(rows, list) and len(rows) == 320, "Expected 320 annual groups")
    groups, labels, active, months = {}, {}, set(), set()
    for r in rows:
        require(isinstance(r, dict) and set(r) == GROUP_FIELDS, "Unexpected annual fields")
        fips, hazard = county(r)
        require((fips, hazard) not in groups, "Duplicate annual group")
        groups[fips, hazard] = r
        require(labels.setdefault(fips, r["county_name"]) == r["county_name"], "Conflicting county label")
        values = r["months"]
        require(isinstance(values, list) and len(values) == 12
                and all(type(x) is int and x >= 0 for x in values), "Expected 12 monthly counts")
        require(type(r["reported_events"]) is int and sum(values) == r["reported_events"],
                f"Annual total disagrees with months for {fips} {hazard}")
        months.update(i for i, count in enumerate(values) if count)
        if r["reported_events"]:
            active.add(fips)
    require(len(labels) == len(set(labels.values())) == len(active) == 80, "Unexpected county coverage")
    geography = {c["fips"]: c["name"].upper() for c in json.loads(COUNTIES.read_text(encoding="utf-8"))}
    for fips, name in labels.items():
        require(geography.get(fips) == name, f"Check county name against mapped FIPS {fips}")
    require(len(months) == 6, "Unexpected number of months with reports")
    require(sum(r["reported_events"] for r in rows) == 809, "Expected 809 events")
    for hazard in HAZARDS:
        records = [groups[fips, hazard] for fips in labels]
        for r in records:
            rank = 1 + sum(o["reported_events"] > r["reported_events"] for o in records)
            require(type(r["county_rank"]) is int and r["county_rank"] == rank, "Invalid annual rank")
    require(rows == sorted(rows, key=order), "Unexpected ranking order")
    leaders = [{"snapshot_id": SNAPSHOT, "calendar_year": YEAR,
                **{k: v for k, v in r.items() if k != "months"}} for r in rows if r["county_rank"] <= 5]
    saved = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    require(len(leaders) == 24 and leaders == saved["leading_counties"], "Published shortlist mismatch")
    require(groups["27137", "flash flood"]["months"][5] == 32, "June disagrees with replay baseline")


def convert(records):
    """Pack rows from SQL 13 only after checking each against the independent Raw count."""
    require(isinstance(records, list) and len(records) == 3840, "Expected 3,840 monthly records")
    groups = {}
    for row in records:
        require(isinstance(row, dict) and set(row) == EXPORT_FIELDS, "Unexpected SQL export columns")
        require(row["snapshot_id"] == SNAPSHOT and number(row["calendar_year"]) == YEAR,
                "Wrong snapshot or year")
        key = county(row)
        month, count = number(row["month_number"]), number(row["month_events"])
        require(1 <= month <= 12, "Invalid month")
        require(count == number(row["raw_events"]), f"Raw disagrees with Serving at {key}, month {month}")
        annual = {k: row[k] for k in ("county_fips", "county_name", "hazard")}
        annual.update(reported_events=number(row["annual_events"]), county_rank=number(row["county_rank"]))
        if key not in groups:
            groups[key] = dict(annual, months=[None] * 12)
        group = groups[key]
        require(all(group[k] == v for k, v in annual.items()), "Inconsistent annual values")
        require(group["months"][month - 1] is None, "Duplicate monthly record")
        group["months"][month - 1] = count
    rows = sorted(groups.values(), key=order)
    return validate({"snapshot_id": SNAPSHOT, "calendar_year": YEAR, "rows": rows,
                     "provenance": provenance(rows)})


def expand_groups(groups):
    """Restore SQL 13 rows from the grouped BigQuery Studio transport."""
    require(len(groups) == 320, "Expected 320 transfer groups")
    records = []
    for group in groups:
        require(isinstance(group, dict) and "monthly" in group and "group_size" in group
                and isinstance(group["monthly"], str), "Invalid transfer group")
        parts = group["monthly"].split(",")
        require(number(group["group_size"]) == len(parts) == 12, "Incomplete transfer group")
        base = {k: v for k, v in group.items() if k not in ("group_size", "monthly")}
        require(set(base) == EXPORT_FIELDS - {"month_number", "month_events", "raw_events"},
                "Unexpected transfer fields")
        for index, token in enumerate(parts, 1):
            month, events, raw = token.split(":")
            require(number(month) == index, "Expected ordered months")
            records.append(dict(base, month_number=month, month_events=events, raw_events=raw))
    return records


def parse_export(text):
    text = text.lstrip("\ufeff").strip()
    if text.startswith("["):
        rows = json.loads(text)
        if rows and isinstance(rows[0], dict) and "monthly" in rows[0]:
            return expand_groups(rows)
        return rows
    if text.startswith("{"):
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    reader = csv.DictReader(io.StringIO(text))
    require(reader.fieldnames and len(reader.fieldnames) == len(EXPORT_FIELDS), "Unexpected CSV header")
    return list(reader)


def query():
    # One more row than expected ensures extra rows are detected, never truncated to 3,840.
    command = ["bq", "--project_id=seis-732-david", "--location=US", "--format=json", "--quiet",
               "query", "--use_legacy_sql=false", "--maximum_bytes_billed=1073741824", "--max_rows=3841"]
    return subprocess.run(command, input=SQL.read_text(encoding="utf-8"), stdout=subprocess.PIPE,
                          check=True, encoding="utf-8").stdout


def write_export(text, output):
    document = convert(parse_export(text))
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as stage:
        path = Path(stage) / "serving.json"
        path.write_text(json.dumps(document, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
        validate(json.loads(path.read_text(encoding="utf-8")))
        path.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--bq", action="store_true", help="Run SQL 13 using an authenticated bq CLI")
    mode.add_argument("--input", type=Path, help="Saved SQL 13 export (JSON, NDJSON or CSV)")
    mode.add_argument("--check", type=Path, nargs="?", const=OUTPUT, help="Verify an existing serving.json")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="Destination for --bq or --input")
    args = parser.parse_args()
    try:
        if args.check:
            validate(json.loads(args.check.read_text(encoding="utf-8")))
        else:
            text = query() if args.bq else args.input.read_text(encoding="utf-8")
            write_export(text, args.output)
    except (ValueError, OSError, csv.Error, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Serving export failed: {exc}\n")
    print(f"PASS | {SNAPSHOT} | 3,840 monthly counts, 320 annual ranks, 809 events")


if __name__ == "__main__":
    main()
