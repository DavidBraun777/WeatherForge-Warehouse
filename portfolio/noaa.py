"""Rebuild an independent NOAA reference from a pinned public Parquet file.

Run with the DuckDB version in tests/requirements.txt. Only aggregates are saved.
This does not query BigQuery or certify equality with its retained input.
"""
import argparse
import hashlib
import json
from pathlib import Path

SOURCE = "https://storage.googleapis.com/noaa-ncei-ipg/notebooks/data/stormevents/storm_events_database_details/YEAR=2024/data.parquet"
GENERATION = "1795131831140383"
SHA256 = "2c21f01edfee98160a8c5b0bdc1ac3d09d02263677d9e01604a90ecd5dc814e7"
HAZARDS = ("flash flood", "hail", "thunderstorm wind", "tornado")
BASE = Path(__file__).resolve().parent


def build(path):
    import duckdb

    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("NOAA reference changed. Verify its generation and coverage before updating.")
    with duckdb.connect() as db:
        db.read_parquet(str(path), hive_partitioning=False).create_view("details")
        total, unique = db.execute("SELECT COUNT(*), COUNT(DISTINCT EVENT_ID) FROM details").fetchone()
        if total != unique or unique != 69802:
            raise ValueError("Expected one row per event ID in the national details file")
        cells = db.execute("""
            SELECT PRINTF('27%03d', CAST(CZ_FIPS AS INTEGER)) AS fips,
                   UPPER(TRIM(CZ_NAME)) AS county, LOWER(TRIM(EVENT_TYPE)) AS hazard,
                   CAST(BEGIN_YEARMONTH AS INTEGER) - 202400 AS month_number,
                   COUNT(DISTINCT EVENT_ID) AS events
            FROM details
            WHERE CAST(STATE_FIPS AS INTEGER) = 27 AND UPPER(TRIM(CZ_TYPE)) = 'C'
              AND LOWER(TRIM(EVENT_TYPE)) IN ('flash flood','hail','thunderstorm wind','tornado')
            GROUP BY 1,2,3,4
            ORDER BY 1,2,3,4
        """).fetchall()
    names = {}
    counts = {}
    for fips, county, hazard, month, events in cells:
        if not 1 <= month <= 12 or names.setdefault(fips, county) != county:
            raise ValueError("Invalid start month or inconsistent county name")
        counts[fips, hazard, month] = events
    if len(names) != 80 or sum(counts.values()) != 809:
        raise ValueError("Minnesota event or county total changed")

    rows = []
    for hazard in HAZARDS:
        series = {fips: [counts.get((fips, hazard, m), 0) for m in range(1, 13)]
                  for fips in names}
        totals = {fips: sum(months) for fips, months in series.items()}
        for fips in sorted(names, key=lambda key: (-totals[key], key)):
            rows.append(dict(county_fips=fips, county_name=names[fips], hazard=hazard,
                             months=series[fips], reported_events=totals[fips],
                             county_rank=1 + sum(n > totals[fips] for n in totals.values())))
    return dict(snapshot_id="noaa_20261119", calendar_year=2024, rows=rows,
                provenance=dict(source="NOAA NCEI Storm Events Database, event details",
                                url=SOURCE, generation=GENERATION, sha256=SHA256,
                                updated="2026-11-19T23:43:51.265Z", national_event_ids=unique))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet", type=Path, help="Local NOAA Parquet file, see the SOURCE URL in this script")
    parser.add_argument("--output", type=Path, default=BASE / "data/noaa.json")
    args = parser.parse_args()
    data = build(args.parquet)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
