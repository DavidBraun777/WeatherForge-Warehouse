"""Generate or check the two local, aggregate-only WeatherForge Parquet tables."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import duckdb

if __package__:
    from . import serving
else:
    import serving

DATA = serving.OUTPUT.parent
MONTH = "county_hazard_month.parquet"
RANK = "county_hazard_rank.parquet"
MANIFEST = "snapshot_manifest.json"
BASE = {"snapshot_id": "VARCHAR", "calendar_year": "SMALLINT", "county_fips": "VARCHAR",
        "county_name": "VARCHAR", "hazard": "VARCHAR", "reported_events": "INTEGER"}
SCHEMAS = {MONTH: {**BASE, "month_number": "TINYINT"}, RANK: {**BASE, "county_rank": "SMALLINT"}}
KEY = ["snapshot_id", "calendar_year", "county_fips", "hazard"]
CONFIG = {"threads": 1, "autoload_known_extensions": False, "autoinstall_known_extensions": False}


def source():
    return serving.validate(json.loads(serving.OUTPUT.read_text(encoding="utf-8")))


def expected_rows(doc, name):
    """Expand independently of DuckDB to catch reordered months, gaps and duplicates."""
    for row in doc["rows"]:
        keys = (doc["snapshot_id"], doc["calendar_year"], row["county_fips"],
                row["county_name"], row["hazard"])
        if name == MONTH:
            for month, count in enumerate(row["months"], 1):
                yield (*keys, count, month)
        else:
            yield (*keys, row["reported_events"], row["county_rank"])


def manifest(folder, doc):
    files = {}
    for name, schema in SCHEMAS.items():
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or linked Parquet file: {name}")
        payload = path.read_bytes()
        files[name] = {
            "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
            "rows": 3840 if name == MONTH else 320,
            "key": KEY + (["month_number"] if name == MONTH else []), "schema": schema,
        }
    return {"snapshot_id": doc["snapshot_id"], "calendar_year": doc["calendar_year"],
            "source": "serving.json", **doc["provenance"], "compression": "ZSTD", "files": files}


def verify(folder=DATA):
    """Check hashes before opening the tables. Verify every column, type and value."""
    doc = source()
    expected = manifest(folder, doc)
    path = folder / MANIFEST
    if path.is_symlink() or json.loads(path.read_text(encoding="utf-8")) != expected:
        raise ValueError("Parquet manifest or file checksum mismatch")
    with duckdb.connect(config=CONFIG) as db:
        for name, schema in SCHEMAS.items():
            path = str(folder / name)
            table = db.read_parquet(path, hive_partitioning=False)
            if table.columns != list(schema) or list(map(str, table.types)) != list(schema.values()):
                raise ValueError(f"Unexpected schema in {name}")
            codecs = db.execute("SELECT DISTINCT compression FROM parquet_metadata(?)", [path]).fetchall()
            if codecs != [("ZSTD",)]:
                raise ValueError(f"Unexpected compression in {name}")
            rows = table.fetchall()
            if any(None in row for row in rows) or sorted(rows) != sorted(expected_rows(doc, name)):
                raise ValueError(f"Rows differ from serving.json in {name}")
    return expected


def generate(folder=DATA):
    doc = source()
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as name:
        stage = Path(name)
        with duckdb.connect(config=CONFIG) as db:
            db.execute("""
                CREATE TEMP TABLE annual AS
                SELECT ?::VARCHAR AS snapshot_id, ?::SMALLINT AS calendar_year,
                       src.county_fips, src.county_name, src.hazard,
                       src.reported_events::INTEGER AS reported_events,
                       src.county_rank::SMALLINT AS county_rank, src.months
                FROM (SELECT unnest(?) AS src)
            """, [doc["snapshot_id"], doc["calendar_year"], doc["rows"]])
            db.execute("""
                COPY (SELECT * EXCLUDE (months) FROM annual
                      ORDER BY hazard, county_rank, county_fips)
                TO ? (FORMAT PARQUET, COMPRESSION ZSTD)
            """, [str(stage / RANK)])
            db.execute("""
                COPY (SELECT snapshot_id, calendar_year, county_fips, county_name, hazard,
                             unnest(months)::INTEGER AS reported_events,
                             generate_subscripts(months, 1)::TINYINT AS month_number
                      FROM annual ORDER BY hazard, county_fips, month_number)
                TO ? (FORMAT PARQUET, COMPRESSION ZSTD)
            """, [str(stage / MONTH)])
        (stage / MANIFEST).write_text(json.dumps(manifest(stage, doc), indent=2) + "\n",
                                      encoding="utf-8", newline="\n")
        verify(stage)
        # Publish the manifest last so readers will reject any partial replacement.
        for artifact in (MONTH, RANK, MANIFEST):
            (stage / artifact).replace(folder / artifact)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the saved files without writing")
    args = parser.parse_args()
    try:
        if args.check:
            verify()
        else:
            generate()
    except (ValueError, OSError, duckdb.Error) as exc:
        parser.exit(1, f"Parquet verification failed: {exc}\n")
    print("PASS | Parquet matches serving.json | 3,840 monthly and 320 annual rows")
