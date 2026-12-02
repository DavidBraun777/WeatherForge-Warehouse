#!/usr/bin/env python3
"""Render a bounded BigQuery P3 replay from the real P2/P3 SQL.

No cloud calls. Run from any directory; generated SQL is committed for review.
The production scripts remain unchanged. Test-only substitutions are listed in
07_prepare_reliability.sql; the manifest binds every routine to its input file.
"""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
PROJECT = 'seis-732-david'
TEST_ID = 'p3_replay_20261202_01'
P2_ID = 'p2_20261201_01'
RAW = f'{PROJECT}.wf_p3_test_raw'
CUR = f'{PROJECT}.wf_p3_test_curated'
SERV = f'{PROJECT}.wf_p3_test_serving'
EV = f'{PROJECT}.wf_p3_test_evidence'
SOURCE = f'{EV}.frozen_storms_2024'
NOAA = 'bigquery-public-data.noaa_historic_severe_storms.storms_2024'
FIELDS = ('event_id', 'state_fips_code', 'event_type', 'cz_type', 'cz_fips_code',
          'cz_name', 'event_begin_time', 'event_end_time', 'location_index')
FIELD_SQL = ', '.join(FIELDS)
STAGES = [('02_ingest.sql', 'ingest'), ('03_curate.sql', 'curate'),
          ('04_acceptance.sql', 'accept'), ('05_serving.sql', 'serve'),
          ('06_serving_check.sql', 'check_report')]


def render(filename):
    sql = (ROOT / 'sql' / filename).read_text()
    sql = sql.replace(f"'{P2_ID}'", f"'{TEST_ID}'")
    for original, test in [('wf_raw', 'wf_p3_test_raw'),
                           ('wf_curated', 'wf_p3_test_curated'),
                           ('wf_serving', 'wf_p3_test_serving')]:
        sql = sql.replace(f'{PROJECT}.{original}', f'{PROJECT}.{test}')
    sql = sql.replace(NOAA, SOURCE)
    sql = sql.replace('bigquery-public-data.noaa_historic_severe_storms.INFORMATION_SCHEMA',
                      f'{EV}.INFORMATION_SCHEMA')
    sql = sql.replace("table_name = 'storms_2024'", "table_name = 'frozen_storms_2024'")
    # Temporary tables survive a procedure call in one BigQuery script. Replace
    # only those work tables when another phase invokes the same routine.
    sql = sql.replace('CREATE TEMP TABLE ', 'CREATE OR REPLACE TEMP TABLE ')
    return sql


def call(stage):
    return f'CALL `{EV}.{stage}`();\n'


def downstream():
    return ''.join(call(s) for s in ['curate', 'accept', 'serve', 'check_report'])


def reset_downstream():
    return f'''-- Reset generated output ONLY in the disposable test namespace.
BEGIN TRANSACTION;
DELETE FROM `{CUR}.fact_event_snapshot` WHERE snapshot_id = '{TEST_ID}';
UPDATE `{CUR}.dim_snapshot`
SET publication_status = 'raw_ready', curated_event_count = NULL, curated_at = NULL
WHERE snapshot_id = '{TEST_ID}';
ASSERT @@row_count = 1 AS 'Exactly one sandbox registry row must be reset.';
COMMIT TRANSACTION;
'''


def save_phase(phase):
    return f'''
-- A record job must follow a successful validate.sql for this exact build.
-- curated_at binds the persisted check to the current curation even when a
-- later rebuild restores the same totals. Counts also recheck current output.
ASSERT (SELECT COUNT(*) = 1 FROM `{EV}.last_report_summary`)
  AS 'Run validate.sql before recording this phase.';
ASSERT (SELECT q.snapshot_id = '{TEST_ID}'
  AND s.publication_status = 'curated_ready' AND s.curated_at IS NOT NULL
  AND q.validated_curated_at = s.curated_at
  AND q.expected_reported_events = s.curated_event_count
  AND q.expected_reported_events = q.observed_reported_events
  AND q.expected_reported_events = (
    SELECT COALESCE(SUM(event_count), 0) FROM `{CUR}.fact_event_snapshot`
    WHERE snapshot_id = '{TEST_ID}')
  AND q.observed_reported_events = (
    SELECT COALESCE(SUM(reported_events), 0)
    FROM `{SERV}.v_county_hazard_month` WHERE snapshot_id = '{TEST_ID}')
  AND q.expected_serving_rows = q.observed_serving_rows
  AND q.monthly_difference_rows = 0 AND q.duplicate_serving_key_groups = 0
  AND q.annual_count_or_rank_differences = 0 AND q.duplicate_annual_key_groups = 0
  FROM `{EV}.last_report_summary` AS q
  JOIN `{CUR}.dim_snapshot` AS s USING (snapshot_id))
  AS 'The saved successful check must match current Curated and Serving output.';
INSERT INTO `{EV}.phase_monthly`
SELECT '{phase}', m.* FROM `{SERV}.v_county_hazard_month` AS m
WHERE snapshot_id = '{TEST_ID}';
INSERT INTO `{EV}.phase_annual`
SELECT '{phase}', a.* FROM `{SERV}.v_county_hazard_rank` AS a
WHERE snapshot_id = '{TEST_ID}';
INSERT INTO `{EV}.phase_summary`
SELECT '{phase}' AS phase, CURRENT_TIMESTAMP() AS observed_at,
  (SELECT COUNT(*) FROM `{RAW}.storms_2024_capture`
   WHERE snapshot_id = '{TEST_ID}') AS annual_raw_rows,
  (SELECT COUNT(*) FROM `{RAW}.storms_2024_capture`
   WHERE snapshot_id = '{TEST_ID}' AND SAFE_CAST(state_fips_code AS INT64) = 27
     AND UPPER(TRIM(cz_type)) = 'C'
     AND LOWER(TRIM(event_type)) IN ('hail','thunderstorm wind','tornado','flash flood'))
     AS eligible_raw_rows,
  (SELECT COUNT(*) FROM `{CUR}.fact_event_snapshot`
   WHERE snapshot_id = '{TEST_ID}') AS curated_event_rows,
  (SELECT SUM(source_row_count) FROM `{CUR}.fact_event_snapshot`
   WHERE snapshot_id = '{TEST_ID}') AS curated_source_row_sum,
  (SELECT COUNT(*) FROM `{CUR}.fact_event_snapshot`
   WHERE snapshot_id = '{TEST_ID}' AND event_id = t.event_id) AS selected_curated_rows,
  (SELECT COALESCE(SUM(event_count),0) FROM `{CUR}.fact_event_snapshot`
   WHERE snapshot_id = '{TEST_ID}' AND event_id = t.event_id) AS selected_event_count,
  (SELECT state_fips_code FROM `{RAW}.storms_2024_capture`
   WHERE snapshot_id = '{TEST_ID}' AND TRIM(event_id) = t.event_id) AS raw_state_value,
  (SELECT reported_events FROM `{SERV}.v_county_hazard_month`
   WHERE snapshot_id = '{TEST_ID}' AND county_fips = t.county_fips
     AND hazard = t.hazard AND month_number = t.month_number) AS selected_month_events,
  (SELECT reported_events FROM `{SERV}.v_county_hazard_rank`
   WHERE snapshot_id = '{TEST_ID}' AND county_fips = t.county_fips
     AND hazard = t.hazard) AS selected_annual_events,
  (SELECT county_rank FROM `{SERV}.v_county_hazard_rank`
   WHERE snapshot_id = '{TEST_ID}' AND county_fips = t.county_fips
     AND hazard = t.hazard) AS selected_annual_rank,
  q.expected_reported_events, q.observed_reported_events,
  q.observed_serving_rows, q.monthly_difference_rows,
  q.duplicate_serving_key_groups, q.annual_count_or_rank_differences,
  q.duplicate_annual_key_groups
FROM `{EV}.change_target` AS t CROSS JOIN `{EV}.last_report_summary` AS q;
'''


def compare(phase, equality=False):
    blocks = []
    for layer, keys in [('monthly', ['snapshot_id','calendar_year','county_fips','county_name','hazard','month_number']),
                        ('annual', ['snapshot_id','calendar_year','county_fips','county_name','hazard'])]:
        # Compare complete rows with multiplicity; no hashes, order, or timestamp
        # exclusions can conceal a difference in an actual Serving column.
        table = f'{EV}.phase_{layer}'
        blocks.append(f'''
INSERT INTO `{EV}.equality_checks`
WITH b AS (
  SELECT row_value, COUNT(*) AS multiplicity FROM (
    SELECT TO_JSON_STRING((SELECT AS STRUCT x.* EXCEPT(phase))) AS row_value
    FROM `{table}` AS x WHERE phase = 'baseline'
  ) GROUP BY row_value
), a AS (
  SELECT row_value, COUNT(*) AS multiplicity FROM (
    SELECT TO_JSON_STRING((SELECT AS STRUCT x.* EXCEPT(phase))) AS row_value
    FROM `{table}` AS x WHERE phase = '{phase}'
  ) GROUP BY row_value
)
SELECT '{phase}', '{layer}',
  (SELECT COALESCE(SUM(multiplicity),0) FROM b),
  (SELECT COALESCE(SUM(multiplicity),0) FROM a),
  COUNTIF(b.row_value IS NULL OR a.row_value IS NULL
       OR b.multiplicity IS DISTINCT FROM a.multiplicity)
FROM b FULL OUTER JOIN a USING (row_value);
''')
    if equality:
        blocks.append(f'''ASSERT (SELECT COUNT(*) = 2 AND COUNTIF(
  baseline_rows != observed_rows OR differing_row_values != 0) = 0
  FROM `{EV}.equality_checks` WHERE phase = '{phase}')
  AS 'Full monthly and annual Serving multisets must match baseline exactly.';
''')
    return ''.join(blocks)


header = '''-- GENERATED by scripts/build_p3_reliability.py; do not hand-edit.
-- GoogleSQL, project seis-732-david, location US, session OFF.
-- Configure Maximum bytes billed = 1073741824 in the actual client.
-- This is a bounded replay of RETAINED source data, not a new NOAA extraction.
-- Production Raw and Curated data are never mutated by the test scripts.
'''

prepare = header + f'''
-- Test-only adaptations to original SQL02-06:
-- 1) three destination namespaces and the fixed test snapshot ID;
-- 2) source object/schema check -> frozen retained nine-field input;
-- 3) CREATE OR REPLACE TEMP TABLE for repeat calls within one parent job.
-- All normalization, grain rules, assertions, and report logic are preserved.
CREATE SCHEMA IF NOT EXISTS `{RAW}` OPTIONS(location='US');
CREATE SCHEMA IF NOT EXISTS `{CUR}` OPTIONS(location='US');
CREATE SCHEMA IF NOT EXISTS `{SERV}` OPTIONS(location='US');
CREATE SCHEMA IF NOT EXISTS `{EV}` OPTIONS(location='US');

ASSERT (SELECT COUNT(*) = 1 FROM `{PROJECT}.wf_curated.dim_snapshot`
  WHERE snapshot_id = '{P2_ID}' AND publication_status IN ('curated_ready','published'))
  AS 'The retained P2 capture must exist and be complete.';
CREATE TABLE IF NOT EXISTS `{SOURCE}` AS
SELECT {FIELD_SQL} FROM `{PROJECT}.wf_raw.storms_2024_capture`
WHERE snapshot_id = '{P2_ID}';
-- Compare values AND multiplicity, not just the input row count.
ASSERT (WITH original AS (
  SELECT TO_JSON_STRING(STRUCT({FIELD_SQL})) AS row_value, COUNT(*) AS n
  FROM `{PROJECT}.wf_raw.storms_2024_capture`
  WHERE snapshot_id = '{P2_ID}' GROUP BY row_value
), frozen AS (
  SELECT TO_JSON_STRING(STRUCT({FIELD_SQL})) AS row_value, COUNT(*) AS n
  FROM `{SOURCE}` GROUP BY row_value
)
SELECT COUNT(*) = 0 FROM original FULL OUTER JOIN frozen USING(row_value)
WHERE original.n IS DISTINCT FROM frozen.n)
AS 'Frozen source must exactly preserve all nine-field rows and repetitions.';
CREATE TABLE IF NOT EXISTS `{EV}.input_provenance` AS
SELECT '{P2_ID}' AS retained_snapshot_id, '{NOAA}' AS original_source,
       '{SOURCE}' AS replay_source, CURRENT_TIMESTAMP() AS frozen_at,
       (SELECT COUNT(*) FROM `{SOURCE}`) AS frozen_rows;
'''
manifest = {'generator':'scripts/build_p3_reliability.py','test_snapshot_id':TEST_ID,
            'retained_snapshot_id':P2_ID,'frozen_input':SOURCE,'routines':[]}
for filename, routine in STAGES:
    sql = render(filename)
    prepare += f'\nCREATE OR REPLACE PROCEDURE `{EV}.{routine}`()\nOPTIONS(strict_mode=false)\nBEGIN\n{sql}\nEND;\n'
    manifest['routines'].append({'source_file':f'sql/{filename}',
       'source_sha256':hashlib.sha256((ROOT/'sql'/filename).read_bytes()).hexdigest(),
       'rendered_body_sha256':hashlib.sha256(sql.encode()).hexdigest(),
       'routine':f'{EV}.{routine}'})
prepare += f'\nSELECT * FROM `{EV}.input_provenance`;\n'

run = header + f'''
-- FIRST RUN ONLY. Evidence tables intentionally refuse replacement.
-- If a phase fails after mutation, run09_restore_test.sql after correcting the
-- actual cause. Do not run ingestion during change/restoration.
-- Use one operator. Test input and baseline evidence remain available.
{call('ingest')}{downstream()}
CREATE TABLE `{EV}.change_target` AS
WITH singleton AS (
  SELECT TRIM(event_id) AS event_id FROM `{RAW}.storms_2024_capture`
  WHERE snapshot_id = '{TEST_ID}'
  GROUP BY TRIM(event_id) HAVING COUNT(*) = 1
)
SELECT TRIM(r.event_id) AS event_id, r.state_fips_code AS original_state_value,
       '55' AS changed_state_value, m.county_fips, m.county_name, m.hazard,
       m.month_number, m.reported_events AS original_month_events
FROM `{RAW}.storms_2024_capture` AS r
JOIN singleton AS s ON TRIM(r.event_id) = s.event_id
JOIN `{SERV}.v_county_hazard_month` AS m
  ON m.snapshot_id = r.snapshot_id
  AND m.county_fips = FORMAT('%02d%03d',SAFE_CAST(r.state_fips_code AS INT64),
                                        SAFE_CAST(r.cz_fips_code AS INT64))
  AND m.hazard = LOWER(TRIM(r.event_type))
  AND m.month_number = EXTRACT(MONTH FROM r.event_begin_time)
WHERE r.snapshot_id = '{TEST_ID}' AND SAFE_CAST(r.state_fips_code AS INT64) = 27
  AND UPPER(TRIM(r.cz_type)) = 'C' AND m.reported_events >= 2
ORDER BY IF(m.county_fips='27137' AND m.hazard='flash flood',0,1),
         m.county_fips, m.hazard, m.month_number, s.event_id
LIMIT 1;
ASSERT (SELECT COUNT(*) = 1 FROM `{EV}.change_target`)
  AS 'Choose one eligible annual singleton in a group with another event.';
CREATE TABLE `{EV}.phase_monthly` AS
SELECT CAST(NULL AS STRING) AS phase, m.*
FROM `{SERV}.v_county_hazard_month` AS m WHERE FALSE;
CREATE TABLE `{EV}.phase_annual` AS
SELECT CAST(NULL AS STRING) AS phase, a.*
FROM `{SERV}.v_county_hazard_rank` AS a WHERE FALSE;
CREATE TABLE `{EV}.phase_summary` (
  phase STRING, observed_at TIMESTAMP, annual_raw_rows INT64,
  eligible_raw_rows INT64, curated_event_rows INT64, curated_source_row_sum INT64,
  selected_curated_rows INT64, selected_event_count INT64, raw_state_value STRING,
  selected_month_events INT64, selected_annual_events INT64, selected_annual_rank INT64,
  expected_reported_events INT64, observed_reported_events INT64,
  observed_serving_rows INT64, monthly_difference_rows INT64,
  duplicate_serving_key_groups INT64, annual_count_or_rank_differences INT64,
  duplicate_annual_key_groups INT64
);
CREATE TABLE `{EV}.equality_checks` (
  phase STRING, serving_output STRING, baseline_rows INT64,
  observed_rows INT64, differing_row_values INT64
);
{save_phase('baseline')}

-- FULL same-input rerun: clear only disposable generated rows for the test ID,
-- preserving the frozen source, dimensions, and saved baseline evidence.
BEGIN TRANSACTION;
DELETE FROM `{CUR}.fact_event_snapshot` WHERE snapshot_id = '{TEST_ID}';
DELETE FROM `{CUR}.dim_snapshot` WHERE snapshot_id = '{TEST_ID}';
ASSERT @@row_count = 1 AS 'Exactly one sandbox registry row must be removed.';
DELETE FROM `{RAW}.storms_2024_capture` WHERE snapshot_id = '{TEST_ID}';
COMMIT TRANSACTION;
{call('ingest')}{downstream()}{save_phase('same_input_rerun')}{compare('same_input_rerun', True)}

-- Predict BEFORE changing input: one eligible Raw occurrence and one event leave
-- the Minnesota scope; one monthly cell drops1; all annual Raw rows remain.
CREATE TABLE `{EV}.change_prediction` AS
SELECT 'changed' AS phase,
       annual_raw_rows AS expected_raw_rows,
       eligible_raw_rows - 1 AS expected_eligible_raw_rows,
       curated_event_rows - 1 AS expected_curated_rows,
       observed_reported_events - 1 AS expected_serving_events,
       selected_month_events - 1 AS expected_selected_month_events,
       selected_annual_events - 1 AS expected_selected_annual_events
FROM `{EV}.phase_summary` WHERE phase = 'baseline';
ASSERT (SELECT COUNT(*) = 1 FROM `{RAW}.storms_2024_capture` AS r
 JOIN `{EV}.change_target` AS t ON TRIM(r.event_id) = t.event_id
 WHERE snapshot_id = '{TEST_ID}' AND r.state_fips_code = t.original_state_value)
 AS 'Only the chosen original test row may change.';
UPDATE `{RAW}.storms_2024_capture` AS r
SET state_fips_code = t.changed_state_value
FROM `{EV}.change_target` AS t
WHERE r.snapshot_id = '{TEST_ID}' AND TRIM(r.event_id) = t.event_id
  AND r.state_fips_code = t.original_state_value;
ASSERT @@row_count = 1 AS 'The UPDATE must change exactly one test input row.';
{reset_downstream()}{downstream()}{save_phase('changed')}{compare('changed')}
ASSERT (SELECT s.annual_raw_rows = p.expected_raw_rows
  AND s.eligible_raw_rows = p.expected_eligible_raw_rows
  AND s.curated_source_row_sum = p.expected_eligible_raw_rows
  AND s.curated_event_rows = p.expected_curated_rows
  AND s.observed_reported_events = p.expected_serving_events
  AND s.selected_month_events = p.expected_selected_month_events
  AND s.selected_annual_events = p.expected_selected_annual_events
  AND s.selected_curated_rows = 0 AND s.selected_event_count = 0
  AND s.raw_state_value = t.changed_state_value
  FROM `{EV}.phase_summary` AS s CROSS JOIN `{EV}.change_prediction` AS p
  CROSS JOIN `{EV}.change_target` AS t WHERE s.phase = 'changed')
AS 'Observed Raw, Curated and Serving changes must match the saved prediction.';
CREATE TABLE `{EV}.changed_monthly_cells` AS
SELECT b.snapshot_id, b.county_fips, b.county_name, b.hazard, b.month_number,
       b.reported_events AS before_events, a.reported_events AS after_events,
       a.reported_events - b.reported_events AS difference
FROM `{EV}.phase_monthly` AS b JOIN `{EV}.phase_monthly` AS a
USING(snapshot_id,calendar_year,county_fips,county_name,hazard,month_number)
WHERE b.phase = 'baseline' AND a.phase = 'changed'
  AND b.reported_events != a.reported_events;
ASSERT (SELECT COUNT(*) = 1 AND COUNTIF(difference=-1) = 1
 FROM `{EV}.changed_monthly_cells`)
 AS 'Exactly one monthly Serving cell must decrease by one.';
ASSERT (SELECT baseline_rows = observed_rows AND differing_row_values = 2
 FROM `{EV}.equality_checks` WHERE phase='changed' AND serving_output='monthly')
 AS 'Monthly output must change only the old/new representation of one row.';

-- Restore the exact original cell with UPDATE. Start AFTER ingestion again.
UPDATE `{RAW}.storms_2024_capture` AS r
SET state_fips_code = t.original_state_value
FROM `{EV}.change_target` AS t
WHERE r.snapshot_id = '{TEST_ID}' AND TRIM(r.event_id) = t.event_id
  AND r.state_fips_code = t.changed_state_value;
ASSERT @@row_count = 1 AS 'Restoration must UPDATE exactly one test input row.';
{reset_downstream()}{downstream()}{save_phase('restored')}{compare('restored', True)}
-- Restore all original source values and repetitions, not merely row counts.
CREATE TABLE `{EV}.restored_input_check` AS
WITH frozen AS (
 SELECT TO_JSON_STRING(STRUCT({FIELD_SQL})) AS row_value, COUNT(*) AS n
 FROM `{SOURCE}` GROUP BY row_value
), restored AS (
 SELECT TO_JSON_STRING(STRUCT({FIELD_SQL})) AS row_value, COUNT(*) AS n
 FROM `{RAW}.storms_2024_capture`
 WHERE snapshot_id = '{TEST_ID}' GROUP BY row_value
)
SELECT COUNTIF(frozen.n IS DISTINCT FROM restored.n) AS differing_raw_row_values
FROM frozen FULL OUTER JOIN restored USING(row_value);
ASSERT (SELECT differing_raw_row_values=0 FROM `{EV}.restored_input_check`)
 AS 'Restored Raw must match the frozen nine-field input as an exact multiset.';
ASSERT (SELECT selected_curated_rows=1 AND selected_event_count=1
 AND raw_state_value=(SELECT original_state_value FROM `{EV}.change_target`)
 FROM `{EV}.phase_summary` WHERE phase='restored')
 AS 'The selected Curated event and exact original input value must be restored.';

SELECT * FROM `{EV}.phase_summary` ORDER BY observed_at;
SELECT * FROM `{EV}.equality_checks` ORDER BY phase, serving_output;
SELECT * FROM `{EV}.changed_monthly_cells`;
SELECT * FROM `{EV}.restored_input_check`;
'''

recovery = header + f'''
-- Recovery only if the reliability workflow stops after the UPDATE. The saved original literal and
-- singleton ID are retained before mutation. This is safe if already restored.
ASSERT (SELECT COUNT(*)=1 FROM `{EV}.change_target`)
 AS 'A recorded test target is required; never guess the original value.';
ASSERT (SELECT COUNT(*)=1 FROM `{RAW}.storms_2024_capture` AS r
 JOIN `{EV}.change_target` AS t ON TRIM(r.event_id)=t.event_id
 WHERE r.snapshot_id='{TEST_ID}'
 AND r.state_fips_code IN(t.original_state_value,t.changed_state_value))
 AS 'Exactly the known test row must exist in an expected state.';
UPDATE `{RAW}.storms_2024_capture` AS r
SET state_fips_code=t.original_state_value
FROM `{EV}.change_target` AS t
WHERE r.snapshot_id='{TEST_ID}' AND TRIM(r.event_id)=t.event_id;
ASSERT @@row_count=1 AS 'Exactly one test input row must be restored.';
{reset_downstream()}{call('curate')}
SELECT 'Input restored and Curated rebuilt. Run08_reliability/validate.sql, then08_reliability/08_restored_record.sql to compare the full output before claiming PASS.' AS status;
'''

# The publication script re-executes the actual independent gates in one job.
# BEGIN blocks permit each script's local variable names without changing SQL.
publish = header.replace('-- Production Raw and Curated data are never mutated by the test scripts.\n', '')
publish += '-- PRODUCTION publication: run after05 and the completed test evidence.\n'
publish += '-- Re-run both independent check scripts before changing readiness.\n'
for filename in ['04_acceptance.sql', '06_serving_check.sql']:
    publish += '\nBEGIN\n' + (ROOT/'sql'/filename).read_text() + '\nEND;\n'
publish += f'''
UPDATE `{PROJECT}.wf_curated.dim_snapshot`
SET publication_status='published'
WHERE snapshot_id='{P2_ID}' AND publication_status IN('curated_ready','published');
ASSERT @@row_count=1 AS 'Exactly one compatible completed capture must be published.';
ASSERT (SELECT COUNT(DISTINCT snapshot_id)=1
 AND COUNTIF(snapshot_id='{P2_ID}')=COUNT(*)
 FROM `{PROJECT}.wf_serving.v_current_county_hazard_month`)
 AS 'Current report must contain exactly one published capture.';
SELECT snapshot_id, COUNT(*) AS monthly_rows, SUM(reported_events) AS reported_events
FROM `{PROJECT}.wf_serving.v_current_county_hazard_month` GROUP BY snapshot_id;
SELECT * FROM `{PROJECT}.wf_serving.v_current_county_hazard_rank`
WHERE county_rank<=5 ORDER BY hazard,county_rank,county_fips;
'''

# Execute one file per parent job, retaining the same 1 GiB cap. The original
# one-job replay exceeded that cumulative cap before its baseline was recorded.
# Keep the existing phase SQL and assertions, splitting only at named boundaries.
def split_once(text, marker):
    assert text.count(marker) == 1, f'Expected one phase boundary: {marker!r}'
    return text.split(marker, 1)


_, baseline_tail = split_once(run,
    '-- Use one operator. Test input and baseline evidence remain available.\n'
    + call('ingest') + downstream())
baseline_record, rerun_tail = split_once(baseline_tail, '-- FULL same-input rerun:')
rerun_prefix, rerun_record_tail = split_once(rerun_tail, call('ingest') + downstream())
rerun_record, change_tail = split_once(rerun_record_tail, '-- Predict BEFORE changing input:')
change_segment, restore_tail = split_once(change_tail,
    '-- Restore the exact original cell with UPDATE. Start AFTER ingestion again.')
change_prefix, changed_record = split_once(change_segment, downstream())
restore_prefix, restored_record = split_once(restore_tail, downstream())

phase_header = header + '''
-- Run each file as a SEPARATE complete BigQuery job with the same 1 GiB cap.
-- Sequence: build -> validate.sql -> record, repeated for all four phases.
-- Keep one operator and preserve the frozen input and saved baseline evidence.
'''
validate = phase_header + f'''
-- Reusable gate between each build and its record. A failed check never
-- replaces last_report_summary; record jobs also reject an older curated_at.
{call('accept')}{call('serve')}{call('check_report')}
CREATE OR REPLACE TABLE `{EV}.last_report_summary` AS
SELECT q.*, s.curated_at AS validated_curated_at,
       CURRENT_TIMESTAMP() AS validated_at
FROM p3_report_summary AS q
JOIN `{CUR}.dim_snapshot` AS s USING (snapshot_id)
WHERE q.snapshot_id = '{TEST_ID}';
SELECT * FROM `{EV}.last_report_summary`;
'''
outputs = {
    '07_prepare_reliability.sql': prepare,
    '08_reliability/01_baseline_build.sql': phase_header
        + '-- First use only; an already completed baseline is resumed with validate.sql.\n'
        + call('ingest') + call('curate'),
    '08_reliability/02_baseline_record.sql': phase_header
        + '-- Run validate.sql first. Baseline evidence intentionally refuses replacement.\n'
        + baseline_record,
    '08_reliability/03_rerun_build.sql': phase_header
        + f"ASSERT (SELECT COUNT(*) = 1 FROM `{EV}.phase_summary` WHERE phase = 'baseline')\n"
        + "  AS 'Save the baseline before resetting the disposable test output.';\n"
        + '-- FULL same-input rerun:' + rerun_prefix + call('ingest') + call('curate'),
    '08_reliability/04_rerun_record.sql': phase_header + rerun_record,
    '08_reliability/05_change_build.sql': phase_header
        + f"ASSERT (SELECT COUNT(*) = 2 AND COUNTIF(baseline_rows != observed_rows OR differing_row_values != 0) = 0\n"
        + f"  FROM `{EV}.equality_checks` WHERE phase = 'same_input_rerun')\n"
        + "  AS 'Record a passing same-input comparison before changing input.';\n"
        + '-- Predict BEFORE changing input:' + change_prefix + call('curate'),
    '08_reliability/06_changed_record.sql': phase_header + changed_record,
    '08_reliability/07_restore_build.sql': phase_header
        + f"ASSERT (SELECT COUNT(*) = 1 FROM `{EV}.phase_summary` WHERE phase = 'changed')\n"
        + "  AS 'Record the changed result before normal restoration; use09 for failure recovery.';\n"
        + '-- Restore the exact original cell with UPDATE. Start AFTER ingestion again.'
        + restore_prefix + call('curate'),
    '08_reliability/08_restored_record.sql': phase_header + restored_record,
    '08_reliability/validate.sql': validate,
    '09_restore_test.sql': recovery,
    '10_publish.sql': publish,
}
manifest['execution'] = {
    'maximum_bytes_billed_per_parent_job': 1073741824,
    'instruction': 'Run each file as a separate complete job; validate between every build and record.',
    'validation_file': 'sql/08_reliability/validate.sql',
    'phase_files': [f'sql/{name}' for name in outputs
                    if name.startswith('08_reliability/') and not name.endswith('/validate.sql')],
    'persisted_validation': f'{EV}.last_report_summary',
    'validation_freshness_key': ['snapshot_id', 'validated_curated_at'],
}
for name, sql in outputs.items():
    path = ROOT/'sql'/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(sql.rstrip() + '\n')
# Remove only the obsolete file produced by this generator.
(ROOT/'sql'/'08_run_reliability.sql').unlink(missing_ok=True)
(ROOT/'scripts'/'p3_render_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({name:len(sql.rstrip()) + 1 for name,sql in outputs.items()},indent=2))
