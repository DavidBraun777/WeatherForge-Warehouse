"""Regression checks for the saved edition, separate from the SQL fixture tests."""
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from build_report import BASE, INPUTS, read, validate, verify_display


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.inputs = [read(path) for path in INPUTS]
        self.summary = self.inputs[2]
        self.rows = self.summary["leading_counties"]

    def test_competition_ranks_and_display(self):
        lost = validate(*self.inputs)
        self.assertEqual([(r["county_fips"], r["county_rank"]) for r in lost],
                         [("27169", 5), ("27099", 2), ("27137", 2), ("27161", 2)])
        verify_display(BASE / "report", self.rows, lost)

    def test_row_cap_cannot_discard_a_tied_county(self):
        self.rows[:] = [r for r in self.rows if r["county_fips"] != "27169"]
        with self.assertRaisesRegex(ValueError, "Curated result D"):
            validate(*self.inputs)

    def test_correct_total_cannot_excuse_a_wrong_month(self):
        self.summary["phases"][0]["selected_month_events"] = 31
        with self.assertRaisesRegex(ValueError, "Replay evidence"):
            validate(*self.inputs)

    def test_unpublished_snapshot_rejected(self):
        self.summary["production_capture"][0]["publication_status"] = "curated_ready"
        with self.assertRaisesRegex(ValueError, "Wrong release"):
            validate(*self.inputs)

    def test_wrong_count_in_html_rejected_even_if_csv_is_correct(self):
        lost = validate(*self.inputs)
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "report"
            shutil.copytree(BASE / "report", folder)
            page = folder / "index.html"
            html = page.read_text(encoding="utf-8")
            page.write_text(html.replace("<strong>32</strong>", "<strong>31</strong>"),
                            encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "HTML table mismatch"):
                verify_display(folder, self.rows, lost)


if __name__ == "__main__":
    unittest.main()
