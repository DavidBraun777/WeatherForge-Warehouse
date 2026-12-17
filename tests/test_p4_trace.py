"""Synthetic checks of the read-only P4 query using the existing P2 SQL adapter."""

import unittest

from test_p2_sql_logic import SNAPSHOT, duckdb, run_script, seed_raw


class P4TraceTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        seed_raw(self.db)
        # St. Louis has two June locations for E3 and one July event E4.
        # Alpha has three January events, so St. Louis ranks second for the year.
        self.db.execute("""UPDATE storms_2024_capture SET event_type=' Flash Flood ',
            cz_fips_code='001', cz_name='Alpha' WHERE event_id IN ('E1','E2')""")
        self.db.execute("""UPDATE storms_2024_capture SET event_type='Flash Flood',
            cz_fips_code='137', cz_name='ST. LOUIS', event_begin_time='2024-06-01',
            event_end_time='2024-06-02' WHERE event_id='E3'""")
        self.db.execute("""INSERT INTO storms_2024_capture
            SELECT * REPLACE ('E4' AS event_id, TIMESTAMP '2024-07-01' AS event_begin_time,
                              TIMESTAMP '2024-07-02' AS event_end_time)
            FROM storms_2024_capture WHERE event_id='E3' AND location_index='1'
            UNION ALL
            SELECT * REPLACE ('E5' AS event_id) FROM storms_2024_capture WHERE event_id='E1'""")
        self.db.execute("UPDATE dim_snapshot SET raw_row_count=raw_row_count+2")
        for script in ('03_curate.sql', '04_acceptance.sql', '05_serving.sql'):
            run_script(self.db, script)

    def trace(self):
        run_script(self.db, '12_p4_trace.sql')
        return self.db.fetchall()

    def test_publication_gate_and_rank_before_county_filter(self):
        self.assertEqual(self.trace(), [])
        self.db.execute("UPDATE dim_snapshot SET publication_status='published'")
        self.assertEqual(self.trace(), [(SNAPSHOT, 2024, 6, '27137', 'flash flood',
                                         2, 1, 1, 1, 2, 2)])

    def test_later_published_capture_cannot_change_trace(self):
        self.db.execute("UPDATE dim_snapshot SET publication_status='published'")
        self.db.execute("""INSERT INTO dim_snapshot SELECT 'later',
            '2026-12-02 12:00:00', source_table, scope_version, transform_version,
            'published', 1, 1, '2026-12-02 12:30:00' FROM dim_snapshot""")
        self.db.execute("""INSERT INTO storms_2024_capture
            SELECT * REPLACE ('later' AS snapshot_id, 'NEW' AS event_id,
                              TIMESTAMP '2026-12-02 12:00:00' AS captured_at)
            FROM storms_2024_capture WHERE event_id='E3' AND location_index='1'""")
        self.db.execute("""INSERT INTO fact_event_snapshot
            SELECT * REPLACE ('later' AS snapshot_id, 'NEW' AS event_id, 1 AS source_row_count)
            FROM fact_event_snapshot WHERE event_id='E3'""")
        self.assertEqual(self.db.execute(
            "SELECT DISTINCT snapshot_id FROM v_current_county_hazard_rank"
        ).fetchall(), [('later',)])
        self.assertEqual(self.trace(), [(SNAPSHOT, 2024, 6, '27137', 'flash flood',
                                         2, 1, 1, 1, 2, 2)])
