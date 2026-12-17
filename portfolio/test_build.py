"""Exercise both explorer data paths without writing a site or touching real exports."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lxml import html

if __package__:
    from . import build, serving, test_serving
else:
    import build
    import serving
    import test_serving


class ExplorerBuildTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.export = Path(tmp.name) / "serving.json"

    def rendered(self):
        output = build.render(self.export)
        self.assertNotRegex(output, r"@@[A-Z]+@@")
        page = html.fromstring(output)
        self.assertFalse(page.xpath("//script[@src] | //link[@rel='stylesheet']"))
        records, = page.xpath("//script[@id='records' and @type='application/json']/text()")
        return page, json.loads(records)

    def test_missing_export_keeps_preview_and_warehouse_evidence_separate(self):
        page, data = self.rendered()
        self.assertIn("NOAA", page.get_element_by_id("explore").text_content())
        self.assertEqual(data["atlas"]["snapshot_id"], "noaa_20261119")
        self.assertEqual(data["report"]["snapshot_id"], serving.SNAPSHOT)
        self.assertEqual(data["check"]["snapshot_id"], serving.SNAPSHOT)
        self.assertEqual(data["check"]["outcome"], "PASS")
        self.assertEqual(data["atlas"]["provenance"]["national_event_ids"], 69802)
        mapped = {c["fips"] for c in data["counties"]}
        covered = {r["county_fips"] for r in data["atlas"]["rows"]}
        self.assertEqual(len(mapped - covered), 7)
        self.assertTrue(any(0 in r["months"] for r in data["atlas"]["rows"]))
        self.assertFalse(self.export.exists())

    def test_verified_export_replaces_only_the_atlas(self):
        _, preview = self.rendered()
        serving.write_export(json.dumps(test_serving.fixture()), self.export)
        page, data = self.rendered()
        self.assertIn("BigQuery", page.get_element_by_id("explore").text_content())
        self.assertEqual(data["atlas"]["snapshot_id"], serving.SNAPSHOT)
        self.assertEqual(data["atlas"], json.loads(self.export.read_text()))
        self.assertNotEqual(data["atlas"]["rows"], preview["atlas"]["rows"])
        for key in ("report", "facts", "check", "phases", "counties"):
            self.assertEqual(data[key], preview[key])

    def test_present_but_invalid_export_never_falls_back_to_preview(self):
        doc = serving.convert(test_serving.fixture())
        doc["provenance"]["rows_sha256"] = "0" * 64
        for invalid in ("{", "{}", build.read(build.BASE / "data/noaa.json"), json.dumps(doc)):
            with self.subTest(length=len(invalid)), self.assertRaises(ValueError):
                self.export.write_text(invalid, encoding="utf-8")
                build.render(self.export)

    def test_missing_symlink_target_is_an_error(self):
        try:
            self.export.symlink_to(self.export.with_name("absent.json"))
        except OSError:
            self.skipTest("Symbolic links unavailable")
        with self.assertRaises((ValueError, OSError)):
            build.render(self.export)

    def assert_invalid_input(self, path, text):
        original = build.read
        with patch.object(build, "read", lambda p: text if p == path else original(p)):
            with self.assertRaises(ValueError):
                build.load_data(self.export)

    def test_tampered_preview_and_boundaries_are_rejected(self):
        for path in (build.BASE / "data/noaa.json", serving.COUNTIES):
            with self.subTest(file=path.name):
                # Even a semantically valid reserialization breaks the pinned file digest.
                self.assert_invalid_input(path, build.read(path) + " ")

    def test_playback_preserves_order_counts_and_rank(self):
        _, data = self.rendered()
        timeline = [(p["phase"], p["raw_state_value"], p["annual_raw_rows"], p["eligible_raw_rows"],
                     p["selected_month_events"], p["observed_reported_events"], p["selected_annual_rank"])
                    for p in data["phases"]]
        self.assertEqual(timeline, [
            ("baseline", "27", 85896, 885, 32, 809, 1),
            ("same_input_rerun", "27", 85896, 885, 32, 809, 1),
            ("changed", "55", 85896, 884, 31, 808, 1),
            ("restored", "27", 85896, 885, 32, 809, 1),
        ])
        self.assertEqual(data["report"]["reported_events"], 809)

    def test_replay_rejects_wrong_target_incomplete_comparison_or_failed_check(self):
        for field, key, value in (("changed_monthly_cells", "month_number", 7),
                                  ("full_row_comparisons", "baseline_rows", 0),
                                  ("phases", "monthly_difference_rows", 1)):
            with self.subTest(field=field):
                evidence = json.loads(build.read(serving.EVIDENCE))
                evidence[field][0][key] = value
                self.assert_invalid_input(serving.EVIDENCE, json.dumps(evidence))


if __name__ == "__main__":
    unittest.main()
