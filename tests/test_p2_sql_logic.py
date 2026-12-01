"""Exercise the repository's actual P2 SQL against synthetic in-memory records.

Run: python -m unittest discover -s tests -v
Install tests/requirements.txt first. SQLGlot translates GoogleSQL expressions
to DuckDB; the harness binds the capture variable and evaluates ASSERT gates.
These tests do NOT validate BigQuery jobs, IAM, billing, transaction behavior,
or live NOAA results. They do not supply the assignment's observed P2 evidence.
"""

from pathlib import Path
import unittest

import duckdb
import sqlglot
from sqlglot import exp


ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = "p2_20261201_01"
SOURCE = "bigquery-public-data.noaa_historic_severe_storms.storms_2024"
CAPTURED_AT = "2026-12-01 12:00:00"


class GateFailure(AssertionError):
    """An actual SQL assertion evaluated to FALSE or NULL in the local fixture."""


def rewrite(node):
    if isinstance(node, exp.Table) and node.catalog == "seis-732-david":
        node.set("catalog", None)
        node.set("db", None)
    if isinstance(node, exp.Column) and node.name == "v_snapshot_id":
        return exp.Literal.string(SNAPSHOT)
    if isinstance(node, exp.Create) and node.args.get("properties"):
        # Keep TEMP semantics; clustering/descriptions are BigQuery storage DDL.
        properties = node.args["properties"]
        properties.set("expressions", [p for p in properties.expressions
                                      if isinstance(p, exp.TemporaryProperty)])
    return node


def run_script(db, filename):
    """Run actual statements, adapting only dialect/storage/scripting syntax."""
    nodes = sqlglot.parse((ROOT / "sql" / filename).read_text(), read="bigquery")
    for original in nodes:
        if isinstance(original, exp.Declare):
            # Both tested scripts declare only this one capture selector.
            names = [v.name for item in original.expressions for v in item.this]
            if names != ["v_snapshot_id"]:
                raise ValueError(f"Unexpected script variables: {names}")
            continue
        node = original.transform(rewrite)
        assertions = [n for n in node.walk()
                      if isinstance(n, exp.Anonymous) and n.name.upper() == "ASSERT"]
        if assertions:
            if not isinstance(node, exp.Alias) or len(assertions) != 1:
                raise ValueError("Unexpected ASSERT representation")

            def unwrap(n):
                if isinstance(n, exp.Anonymous) and n.name.upper() == "ASSERT":
                    expression = n.expressions[0].copy()
                    return (exp.Subquery(this=expression)
                            if isinstance(expression, exp.Query) else expression)
                return n

            predicate = node.this.transform(unwrap)
            result = db.execute(exp.select(predicate).sql(dialect="duckdb")).fetchone()[0]
            if result is not True:
                raise GateFailure(node.alias)
        else:
            db.execute(node.sql(dialect="duckdb"))


def seed_raw(db):
    """A synthetic retained annual capture, including one definite outsider."""
    db.execute("""CREATE TABLE storms_2024_capture (
        snapshot_id VARCHAR, captured_at TIMESTAMP, source_table VARCHAR,
        event_id VARCHAR, state_fips_code VARCHAR, event_type VARCHAR,
        cz_type VARCHAR, cz_fips_code VARCHAR, cz_name VARCHAR,
        event_begin_time TIMESTAMP, event_end_time TIMESTAMP, location_index VARCHAR
    )""")
    records = [
        ("E1", "27", "Hail", "C", "001", "Alpha", "1"),
        ("E2", "27", "Hail", "C", "003", "Beta", "1"),
        ("E3", "27", "Hail", "C", "003", "Beta", "1"),
        ("E3", "27", "Hail", "C", "003", "Beta", "2"),
        ("OUT", "01", None, "C", "001", "Outside", "1"),
    ]
    db.executemany("INSERT INTO storms_2024_capture VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", [
        (SNAPSHOT, CAPTURED_AT, SOURCE, *row[:6],
         "2024-01-01 12:00:00", "2024-01-01 12:05:00", row[6]) for row in records
    ])
    db.execute("""CREATE TABLE dim_snapshot (
        snapshot_id VARCHAR, captured_at TIMESTAMP, source_table VARCHAR,
        scope_version VARCHAR, transform_version VARCHAR, publication_status VARCHAR,
        raw_row_count BIGINT, curated_event_count BIGINT, curated_at TIMESTAMP
    )""")
    db.execute("INSERT INTO dim_snapshot VALUES(?,?,?,?,?,?,?,?,?)", [
        SNAPSHOT, CAPTURED_AT, SOURCE, "mn_2024_county_four_hazards_v1",
        "wf_event_v1", "raw_ready", len(records), None, None
    ])


class P2SqlLogicTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        seed_raw(self.db)

    def tearDown(self):
        self.db.close()

    def curate(self):
        run_script(self.db, "03_curate.sql")

    def accept(self):
        run_script(self.db, "04_acceptance.sql")

    def violations(self, metric):
        return self.db.execute(
            "SELECT violations FROM acceptance_metrics WHERE metric=?", [metric]
        ).fetchone()[0]

    def test_all_three_scripts_parse_without_fallback_commands(self):
        for filename in ("02_ingest.sql", "03_curate.sql", "04_acceptance.sql"):
            nodes = sqlglot.parse((ROOT / "sql" / filename).read_text(), read="bigquery")
            self.assertTrue(nodes)
            self.assertFalse(any(isinstance(n, exp.Command) for n in nodes), filename)

    def test_repeated_locations_count_once_and_known_outsider_is_retained(self):
        self.curate()
        self.accept()
        self.assertEqual(self.db.execute(
            "SELECT COUNT(*), SUM(event_count), SUM(source_row_count) FROM fact_event_snapshot"
        ).fetchone(), (3, 3, 4))
        self.assertEqual(self.db.execute(
            "SELECT publication_status, raw_row_count, curated_event_count FROM dim_snapshot"
        ).fetchone(), ("curated_ready", 5, 3))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM dim_date").fetchone()[0], 366)
        self.assertEqual(self.db.execute(
            "SELECT SUM(violations) FROM acceptance_metrics"
        ).fetchone()[0], 0)

    def test_conflicting_out_of_scope_occurrence_blocks_curation(self):
        self.db.execute("""UPDATE storms_2024_capture SET event_id='E3',
            state_fips_code='28', event_type='Hail' WHERE event_id='OUT'""")
        with self.assertRaisesRegex(GateFailure, "conflicting assignments"):
            self.curate()
        self.assertEqual(self.db.execute(
            "SELECT publication_status FROM dim_snapshot"
        ).fetchone()[0], "raw_ready")

    def test_indeterminate_eligibility_blocks_curation(self):
        self.db.execute("""UPDATE storms_2024_capture SET state_fips_code=NULL,
            event_type='Hail' WHERE event_id='OUT'""")
        with self.assertRaisesRegex(GateFailure, "unresolved eligibility"):
            self.curate()

    def test_non2024_target_date_is_rejected_not_silently_filtered(self):
        self.db.execute("""UPDATE storms_2024_capture
            SET event_begin_time='2023-12-31 12:00:00' WHERE event_id='E1'""")
        with self.assertRaisesRegex(GateFailure, "invalid required fields"):
            self.curate()

    def test_conflicting_county_labels_block_curation(self):
        self.db.execute("""UPDATE storms_2024_capture SET cz_name='OTHER'
            WHERE event_id='E3' AND location_index='2'""")
        with self.assertRaisesRegex(GateFailure, "conflicting canonical labels"):
            self.curate()

    def test_raw_provenance_mismatch_blocks_curation(self):
        self.db.execute("""UPDATE storms_2024_capture SET source_table='wrong_source'
            WHERE event_id='E1'""")
        with self.assertRaisesRegex(GateFailure, "provenance"):
            self.curate()

    def test_completed_capture_cannot_be_overwritten(self):
        self.curate()
        with self.assertRaisesRegex(GateFailure, "completed captures are preserved"):
            self.curate()
        self.assertEqual(self.db.execute(
            "SELECT COUNT(*) FROM fact_event_snapshot"
        ).fetchone()[0], 3)

    def test_county_assignment_swap_detected_despite_unchanged_group_totals(self):
        self.curate()
        keys = dict(self.db.execute("SELECT county_fips,county_key FROM dim_county").fetchall())
        self.db.execute("""UPDATE fact_event_snapshot SET county_key=
            CASE event_id WHEN 'E1' THEN ? WHEN 'E2' THEN ? ELSE county_key END""",
            [keys["27003"], keys["27001"]])
        with self.assertRaisesRegex(GateFailure, "C2 failed"):
            self.accept()
        self.assertEqual(self.violations("county_hazard_month_count_differences"), 0)
        self.assertEqual(self.violations("event_membership_assignment_or_source_count_differences"), 2)

    def test_duplicate_dimension_fanout_detected(self):
        self.curate()
        self.db.execute("INSERT INTO dim_county SELECT * FROM dim_county WHERE county_fips='27003'")
        with self.assertRaisesRegex(GateFailure, "C1 failed"):
            self.accept()
        self.assertGreater(self.violations("dimension_join_row_count_difference"), 0)

    def test_missing_dimension_detected(self):
        self.curate()
        self.db.execute("DELETE FROM dim_county WHERE county_fips='27003'")
        with self.assertRaisesRegex(GateFailure, "C1 failed"):
            self.accept()
        self.assertGreater(self.violations("missing_dimension_matches_or_non2024_facts"), 0)

    def test_wrong_source_row_trace_detected(self):
        self.curate()
        self.db.execute("UPDATE fact_event_snapshot SET source_row_count=1 WHERE event_id='E3'")
        with self.assertRaisesRegex(GateFailure, "C2 failed"):
            self.accept()
        self.assertGreater(self.violations("event_membership_assignment_or_source_count_differences"), 0)


if __name__ == "__main__":
    unittest.main()
