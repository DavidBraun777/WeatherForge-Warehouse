"""Round-trip the aggregate tables, then deliberately break copies in temporary folders."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import duckdb

if __package__:
    from . import parquet_exports as exports
else:
    import parquet_exports as exports


class ParquetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        exports.generate(self.folder)

    def test_committed_and_regenerated_tables_round_trip(self):
        for folder in (exports.DATA, self.folder):
            info = exports.verify(folder)
            self.assertEqual(info["files"][exports.MONTH]["rows"], 3840)
            self.assertEqual(info["files"][exports.RANK]["rows"], 320)
            with duckdb.connect(config=exports.CONFIG) as db:
                counts = db.execute("""
                    SELECT count(*), sum(reported_events),
                           sum(CASE WHEN reported_events = 0 THEN 1 ELSE 0 END)
                    FROM read_parquet(?)
                """, [str(folder / exports.MONTH)]).fetchone()
                self.assertEqual(counts, (3840, 809, 3531))

    def test_checksum_and_manifest_drift(self):
        path = self.folder / exports.MANIFEST
        original = path.read_bytes()
        path.write_text("{}")
        with self.assertRaisesRegex(ValueError, "checksum"):
            exports.verify(self.folder)
        path.write_bytes(original)
        with (self.folder / exports.MONTH).open("ab") as handle:
            handle.write(b"changed")
        with self.assertRaisesRegex(ValueError, "checksum"):
            exports.verify(self.folder)

    def rewrite(self, query):
        """Simulate a bad generator that also recomputed the file hashes."""
        target = self.folder / exports.MONTH
        altered = self.folder / "bad.parquet"
        with duckdb.connect(config=exports.CONFIG) as db:
            db.read_parquet(str(target)).create_view("observations")
            db.sql(query).write_parquet(str(altered), compression="zstd")
        altered.replace(target)
        manifest = exports.manifest(self.folder, exports.source())
        (self.folder / exports.MANIFEST).write_text(json.dumps(manifest))

    def test_same_total_shifted_to_a_different_month(self):
        self.rewrite("""
            SELECT * REPLACE (CASE
                WHEN county_fips = '27137' AND hazard = 'flash flood' AND month_number = 6 THEN 31
                WHEN county_fips = '27137' AND hazard = 'flash flood' AND month_number = 7 THEN 1
                ELSE reported_events END AS reported_events)
            FROM observations
        """)
        with self.assertRaisesRegex(ValueError, "Rows differ"):
            exports.verify(self.folder)

    def test_numeric_fips_is_rejected(self):
        self.rewrite("SELECT * REPLACE (county_fips::INTEGER AS county_fips) FROM observations")
        with self.assertRaisesRegex(ValueError, "schema"):
            exports.verify(self.folder)

    def test_failed_round_trip_preserves_previous_artifacts(self):
        saved = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        with patch.object(exports, "verify", side_effect=ValueError("failure")):
            with self.assertRaisesRegex(ValueError, "failure"):
                exports.generate(self.folder)
        self.assertEqual(saved, {p.name: p.read_bytes() for p in self.folder.iterdir()})


if __name__ == "__main__":
    unittest.main()
