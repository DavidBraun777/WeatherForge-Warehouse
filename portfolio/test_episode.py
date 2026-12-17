"""Check the published case offline and exercise rejection cases with temporary IDs."""
import unittest

if __package__:
    from . import episode
else:
    import episode


class EpisodeTests(unittest.TestCase):
    def test_timeline_order_overlaps_and_midnight(self):
        case = episode.load()
        self.assertEqual((case["episode_id"], case["date"], case["timezone"]),
                         (193537, "2024-06-18", "CST-6"))
        rows = case["reports"]
        self.assertEqual(len(rows), 32)
        self.assertEqual({r["event_id"] for r in rows}, set(episode.DETAILS))
        self.assertEqual(len({(r["lat"], r["lon"]) for r in rows}), 30)
        self.assertEqual({r["start_date"] for r in rows}, {case["date"]})
        self.assertEqual(sum(r["end_date"] == "2024-06-19" for r in rows), 15)
        self.assertTrue(all((r["start_date"], r["start"]) <= (r["end_date"], r["end"]) for r in rows))
        self.assertEqual((rows[0]["start"], rows[-1]["start"]), ("13:32", "20:02"))
        self.assertEqual(rows, sorted(rows, key=lambda r: (r["start"], r["event_id"])))

    def test_change_of_grain_reverses_leadership(self):
        case = episode.load()
        counties = case["flash_counties"]
        self.assertEqual(len(counties), 26)
        self.assertEqual(sum(c["events"] for c in counties), 76)
        self.assertEqual(sum(c["episodes"] for c in counties), 29)
        self.assertEqual(case["checks"]["flash_episodes"], 16)
        self.assertEqual((counties[0]["county_fips"], counties[0]["events"], counties[0]["episodes"]),
                         ("27137", 32, 1))
        self.assertEqual({c["county_name"] for c in counties if c["episodes"] > 1},
                         {"Winona", "Marshall", "Polk"})

    def test_edited_report_or_summary_is_rejected(self):
        for section, field in (("reports", "location"), ("flash_counties", "episodes")):
            case = episode.load()
            case[section][0][field] = "altered"
            with self.assertRaises(ValueError):
                episode.validate(case)

    def test_reconciliation_rejects_changed_keys_months_or_ranks(self):
        rows = episode.warehouse()["rows"]
        lake = []
        for row in rows:
            for month, n in enumerate(row["months"], 1):
                for _ in range(n):
                    lake.append((len(lake) + 1, row["county_fips"], row["hazard"], month))
        # Synthetic IDs and one fictitious episode test the join, never the actual case.
        details = [key + (1,) for key in lake]
        self.assertEqual(episode.reconcile(lake, details, rows)[2]["events"], 809)
        with self.assertRaisesRegex(ValueError, "event keys"):
            episode.reconcile(lake, [(9000,) + details[0][1:]] + details[1:], rows)
        with self.assertRaisesRegex(ValueError, "Monthly counts"):
            episode.reconcile(lake, details, [dict(rows[0], months=[0] * 12)] + rows[1:])
        with self.assertRaisesRegex(ValueError, "rank"):
            episode.reconcile(lake, details, [dict(rows[0], county_rank=9)] + rows[1:])


if __name__ == "__main__":
    unittest.main()
