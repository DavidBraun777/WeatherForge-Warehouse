"""Exercise the warehouse-backed explorer without writing a site or touching real exports."""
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
        self.export.write_bytes(serving.OUTPUT.read_bytes())

    def rendered(self):
        output = build.render(self.export)
        self.assertNotRegex(output, r"@@[A-Z]+@@")
        page = html.fromstring(output)
        self.assertFalse(page.xpath("//script[@src] | //link[@rel='stylesheet']"))
        records, = page.xpath("//script[@id='records' and @type='application/json']/text()")
        return page, json.loads(records)

    def test_missing_export_blocks_build(self):
        self.export.unlink()
        with self.assertRaises(FileNotFoundError):
            self.rendered()

    def test_document_uses_export_and_agrees_with_the_independent_source(self):
        page, data = self.rendered()
        self.assertIn("BigQuery", page.get_element_by_id("explore").text_content())
        self.assertEqual(data["atlas"], json.loads(build.read(serving.OUTPUT)))
        for key in ("atlas", "report", "check"):
            self.assertEqual(data[key]["snapshot_id"], serving.SNAPSHOT)
        self.assertEqual(data["check"]["outcome"], "PASS")
        reference = json.loads(build.read(build.BASE / "data/noaa.json"))
        self.assertEqual(reference["provenance"]["national_event_ids"], 69802)
        self.assertEqual(data["atlas"]["rows"], reference["rows"])
        mapped = {c["fips"] for c in data["counties"]}
        covered = {r["county_fips"] for r in data["atlas"]["rows"]}
        self.assertEqual(len(mapped - covered), 7)
        self.assertTrue(any(0 in r["months"] for r in data["atlas"]["rows"]))

    def test_redistribution_that_preserves_every_annual_rank_fails(self):
        doc = json.loads(build.read(self.export))
        row = next(r for r in doc["rows"] if r["hazard"] == "hail" and r["months"][5] > 0)
        row["months"][5] -= 1
        row["months"][6] += 1
        doc["provenance"] = serving.provenance(doc["rows"])
        serving.validate(doc)
        self.export.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "independent NOAA"):
            self.rendered()

    def test_present_but_invalid_export_never_falls_back_to_preview(self):
        doc = serving.convert(test_serving.fixture())
        doc["provenance"]["rows_sha256"] = "0" * 64
        for invalid in ("{", "{}", build.read(build.BASE / "data/noaa.json"), json.dumps(doc)):
            with self.subTest(length=len(invalid)), self.assertRaises(ValueError):
                self.export.write_text(invalid, encoding="utf-8")
                build.render(self.export)

    def test_missing_symlink_target_is_an_error(self):
        self.export.unlink()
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

    def test_tampered_reference_and_boundaries_are_rejected(self):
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
