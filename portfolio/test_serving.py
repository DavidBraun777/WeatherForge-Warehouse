"""Temporary synthetic fixtures exercise SQL 13 and the export gate without a cloud job."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import serving
else:
    import serving


def fixture():
    """Synthetic tail and months supplement known leaders in memory for tests only."""
    leaders = json.loads(serving.EVIDENCE.read_text())["leading_counties"]
    counts = {(r["county_fips"], r["hazard"]): r["reported_events"] for r in leaders}
    names = {r["fips"]: r["name"].upper() for r in json.loads(serving.COUNTIES.read_text())}
    counties = sorted(names, key=lambda f: (f not in {k[0] for k in counts}, f))[:80]
    tail = [f for f in counties if (f, "hail") not in counts]
    base, extra = divmod(809 - sum(counts.values()), len(tail))
    for i, fips in enumerate(tail):
        counts[fips, "hail"] = base + int(i < extra)
    records = []
    for hazard in serving.HAZARDS:
        totals = [counts.get((f, hazard), 0) for f in counties]
        for i, (fips, total) in enumerate(zip(counties, totals)):
            peak = 6 if (fips, hazard) == ("27137", "flash flood") else 4 + i % 6
            rank = 1 + sum(value > total for value in totals)
            for month in range(1, 13):
                n = total if month == peak else 0
                records.append(dict(snapshot_id=serving.SNAPSHOT, calendar_year=2024,
                                    county_fips=fips, county_name=names[fips], hazard=hazard,
                                    month_number=month, month_events=n, annual_events=total,
                                    county_rank=rank, raw_events=n))
    return records


class ServingTests(unittest.TestCase):
    def setUp(self):
        self.records = fixture()

    def test_studio_groups_retain_every_raw_count(self):
        groups = []
        for index in range(0, len(self.records), 12):
            months = self.records[index:index + 12]
            group = {k: v for k, v in months[0].items()
                     if k not in ("month_number", "month_events", "raw_events")}
            series = ",".join("{month_number}:{month_events}:{raw_events}".format(**r) for r in months)
            groups.append(dict(group, monthly=series, group_size="12"))
        restored = serving.parse_export(json.dumps(groups))
        self.assertEqual(serving.convert(restored), serving.convert(self.records))
        groups[0]["monthly"] = "1:0:1," + groups[0]["monthly"].split(",", 1)[1]
        with self.assertRaisesRegex(ValueError, "Raw disagrees"):
            serving.convert(serving.expand_groups(groups))
        groups[0]["group_size"] = "11"
        with self.assertRaisesRegex(ValueError, "Incomplete transfer"):
            serving.expand_groups(groups)

    def test_array_ndjson_and_csv_are_equivalent(self):
        expected = serving.convert(self.records)
        self.assertEqual(len(expected["rows"]), 320)
        self.assertEqual(sum(sum(r["months"]) for r in expected["rows"]), 809)
        self.records.reverse()
        csv_buffer = io.StringIO()
        writer = csv.DictWriter(csv_buffer, fieldnames=list(self.records[0]))
        writer.writeheader()
        writer.writerows(self.records)
        for text in [json.dumps(self.records), "\n".join(map(json.dumps, self.records)), csv_buffer.getvalue()]:
            self.assertEqual(serving.convert(serving.parse_export(text)), expected)

    def test_rejects_invalid_cells_and_unexpected_fields(self):
        for key, value in (("calendar_year", 2025), ("snapshot_id", "other"), ("month_number", 0),
                           ("month_events", False), ("raw_events", 2), ("month_events", -1),
                           ("annual_events", None), ("county_rank", 1.5), ("event_id", "unexpected"),
                           ("county_fips", "27002"), ("county_name", "WRONG"), ("hazard", "frost")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                serving.convert([dict(self.records[0], **{key: value})] + self.records[1:])

    def test_rejects_missing_or_duplicate_months_and_inconsistent_annual_values(self):
        with self.assertRaisesRegex(ValueError, "3,840"):
            serving.convert(self.records[:-1])
        with self.assertRaisesRegex(ValueError, "Duplicate monthly"):
            serving.convert(self.records[:-1] + self.records[:1])
        self.records[1]["annual_events"] = 100
        with self.assertRaisesRegex(ValueError, "Inconsistent annual"):
            serving.convert(self.records)

    def test_detects_reordered_months_even_with_unchanged_totals(self):
        doc = serving.convert(self.records)
        group = next(r for r in doc["rows"] if r["hazard"] == "hail")
        group["months"] = group["months"][-1:] + group["months"][:-1]
        with self.assertRaisesRegex(ValueError, "checksum"):
            serving.validate(doc)

    def test_rejects_broken_tie_and_misplaced_june_events(self):
        doc = serving.convert(self.records)
        tied = next(r for r in doc["rows"] if r["hazard"] == "tornado" and r["county_rank"] == 2)
        tied["county_rank"] = 3
        with self.assertRaisesRegex(ValueError, "annual rank"):
            serving.validate(doc)
        flood = next(r for r in self.records if r["county_fips"] == "27137"
                     and r["hazard"] == "flash flood" and r["month_number"] == 6)
        july = self.records[self.records.index(flood) + 1]
        flood.update(month_events=31, raw_events=31)
        july.update(month_events=1, raw_events=1)
        with self.assertRaisesRegex(ValueError, "June"):
            serving.convert(self.records)

    def test_failure_leaves_previous_export_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.json"
            serving.write_export(json.dumps(self.records), path)
            previous = path.read_bytes()
            with self.assertRaises(ValueError):
                serving.write_export("[]", path)
            self.assertEqual(path.read_bytes(), previous)

    @patch.object(serving.subprocess, "run")
    def test_cli_sets_cap_and_detects_overflow(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, "[]")
        self.assertEqual(serving.query(), "[]")
        command = run.call_args.args[0]
        self.assertIn("--maximum_bytes_billed=1073741824", command)
        self.assertIn("--max_rows=3841", command)
        self.assertEqual(run.call_args.kwargs["input"], serving.SQL.read_text())


class ServingSqlTests(unittest.TestCase):
    def test_warehouse_query_requires_publication_and_reads_raw_independently(self):
        # Exercise the same GoogleSQL translation harness as the pipeline tests.
        sys.path.insert(0, str(serving.HERE.parent / "tests"))
        try:
            from test_p2_sql_logic import duckdb, run_script, seed_raw
        except ModuleNotFoundError as exc:
            if exc.name not in {"duckdb", "sqlglot"}:
                raise
            self.skipTest("Install tests/requirements.txt to run the SQL fixture")
        finally:
            sys.path.pop(0)
        with duckdb.connect() as db:
            seed_raw(db)
            run_script(db, "03_curate.sql")
            run_script(db, "05_serving.sql")
            # Match the published capture metadata in a two-county SQL fixture.
            db.execute("UPDATE dim_snapshot SET raw_row_count=85896, curated_event_count=809")
            run_script(db, serving.SQL.name)
            self.assertEqual(db.fetchall(), [])
            db.execute("UPDATE dim_snapshot SET publication_status='published'")
            run_script(db, serving.SQL.name)
            rows = db.fetchall()
            self.assertEqual(len(rows), 96)
            self.assertEqual(sum(r[6] for r in rows), 3)
            self.assertTrue(all(r[6] == r[9] for r in rows))
            db.execute("UPDATE storms_2024_capture SET cz_fips_code='001' WHERE event_id='E2'")
            run_script(db, serving.SQL.name)
            rows = db.fetchall()
            self.assertEqual(sum(r[9] for r in rows), 3)
            self.assertEqual(sum(r[6] != r[9] for r in rows), 2)


if __name__ == "__main__":
    unittest.main()
