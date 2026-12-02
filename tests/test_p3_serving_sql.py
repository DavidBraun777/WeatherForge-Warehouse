"""Local synthetic checks of the actual P3 SQL, using the P2 dialect adapter.

These exercise counting, grouping, publication selection, and change recovery.
They do not establish BigQuery execution, permissions, costs, or live results.
"""

import unittest

import sqlglot
from sqlglot import exp

from test_p2_sql_logic import ROOT, SNAPSHOT, GateFailure, duckdb, run_script, seed_raw


class P3ServingSqlTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        seed_raw(self.db)

    def tearDown(self):
        self.db.close()

    def build(self, check=True):
        for filename in ("03_curate.sql", "04_acceptance.sql", "05_serving.sql"):
            run_script(self.db, filename)
        if check:
            run_script(self.db, "06_serving_check.sql")

    def report(self):
        return self.db.execute(
            "SELECT * FROM v_county_hazard_month "
            "ORDER BY snapshot_id, county_fips, hazard, month_number"
        ).fetchall()

    def reset_downstream(self):
        # Each BigQuery job gets fresh TEMP tables. Remove their local stand-ins.
        for filename in ("03_curate.sql", "04_acceptance.sql", "06_serving_check.sql"):
            for node in sqlglot.parse((ROOT / "sql" / filename).read_text(), read="bigquery"):
                if isinstance(node, exp.Create) and any(
                    isinstance(p, exp.TemporaryProperty)
                    for p in (node.args.get("properties") or exp.Properties()).expressions
                ):
                    self.db.execute("DROP TABLE IF EXISTS " + node.this.sql(dialect="duckdb"))
        self.db.execute("DELETE FROM fact_event_snapshot")
        self.db.execute("""UPDATE dim_snapshot SET publication_status='raw_ready',
            curated_event_count=NULL, curated_at=NULL""")

    def test_repeated_locations_zero_months_rerun_update_and_restore(self):
        self.build()
        before = self.report()
        self.assertEqual(self.db.execute(
            "SELECT SUM(reported_events), COUNT(*) FROM v_county_hazard_month"
        ).fetchone(), (3, 96))  # two represented counties x four hazards x 12 months
        self.assertEqual(self.db.execute(
            "SELECT COUNT(*) FROM v_county_hazard_month WHERE month_number=12 "
            "AND reported_events=0"
        ).fetchone()[0], 8)
        self.reset_downstream()
        self.build()
        self.assertEqual(self.report(), before)

        self.db.execute("UPDATE storms_2024_capture SET state_fips_code='55' WHERE event_id='E2'")
        self.reset_downstream()
        self.build()
        self.assertEqual(self.db.execute(
            "SELECT SUM(reported_events), COUNT(*) FROM v_county_hazard_month"
        ).fetchone(), (2, 96))
        self.assertEqual(self.db.execute(
            "SELECT county_rank FROM v_county_hazard_rank WHERE hazard='hail' "
            "ORDER BY county_fips"
        ).fetchall(), [(1,), (1,)])

        self.db.execute("UPDATE storms_2024_capture SET state_fips_code='27' WHERE event_id='E2'")
        self.reset_downstream()
        self.build()
        self.assertEqual(self.report(), before)

    def test_current_report_excludes_later_unpublished_capture(self):
        self.build()
        self.assertEqual(self.db.execute(
            "SELECT COUNT(*) FROM v_current_county_hazard_month"
        ).fetchone()[0], 0)
        self.db.execute("UPDATE dim_snapshot SET publication_status='published'")
        self.db.execute("""INSERT INTO dim_snapshot SELECT 'later_unpublished',
            '2026-12-02 12:00:00', source_table, scope_version, transform_version,
            'raw_ready', raw_row_count, NULL, NULL FROM dim_snapshot""")
        self.assertEqual(self.db.execute(
            "SELECT DISTINCT snapshot_id FROM v_current_county_hazard_month"
        ).fetchall(), [(SNAPSHOT,)])

    def test_report_check_detects_redistribution_with_same_grand_total(self):
        self.build(check=False)
        self.db.execute("""UPDATE fact_event_snapshot SET county_key=(
            SELECT county_key FROM dim_county WHERE county_fips='27001'
        ) WHERE event_id='E2'""")
        self.assertEqual(self.db.execute(
            "SELECT SUM(reported_events) FROM v_county_hazard_month"
        ).fetchone()[0], 3)
        with self.assertRaisesRegex(GateFailure, "Raw-to-Serving report check failed"):
            run_script(self.db, "06_serving_check.sql")


if __name__ == "__main__":
    unittest.main()
