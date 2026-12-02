-- P2 / GoogleSQL: retain ONE complete annual capture of the nine P1 fields.
-- Run this whole script in seis-732-david, location US, with session mode OFF.
-- Set Maximum bytes billed = 1073741824 in the client/UI (not just this comment).
-- Inspect/dry-run the source SELECT below separately: a multi-statement dry run
-- stops at the first DDL statement and does not validate the entire script.
-- Use one operator at a time. Set the SAME v_snapshot_id in 02, 03 and 04.
-- Existing snapshot IDs are refused; old Raw captures are never replaced.
-- Code preparation is not evidence of a successful BigQuery execution.

DECLARE v_snapshot_id STRING DEFAULT 'p2_20261201_01';
DECLARE v_captured_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP();
DECLARE v_source_table STRING DEFAULT
  'bigquery-public-data.noaa_historic_severe_storms.storms_2024';
DECLARE v_scope_version STRING DEFAULT 'mn_2024_county_four_hazards_v1';
DECLARE v_transform_version STRING DEFAULT 'wf_event_v1';

ASSERT (NULLIF(TRIM(v_snapshot_id), '') IS NOT NULL)
  AS 'Choose a nonblank capture ID and use it in all three scripts.';

-- P0 verified these types on October 21; recheck them for this capture.
ASSERT (
  SELECT COUNT(*) = 9
  FROM `bigquery-public-data.noaa_historic_severe_storms.INFORMATION_SCHEMA.COLUMNS`
  WHERE table_name = 'storms_2024'
    AND (
      (column_name IN ('event_id', 'state_fips_code', 'event_type', 'cz_type',
                      'cz_fips_code', 'cz_name', 'location_index')
        AND data_type = 'STRING')
      OR (column_name IN ('event_begin_time', 'event_end_time')
        AND data_type = 'DATETIME')
    )
) AS 'The nine source fields must retain their documented STRING/DATETIME types.';

-- Permanent DDL must precede the transaction. Existing objects are preserved.
CREATE SCHEMA IF NOT EXISTS `seis-732-david.wf_raw` OPTIONS(location = 'US');
CREATE SCHEMA IF NOT EXISTS `seis-732-david.wf_curated` OPTIONS(location = 'US');

CREATE TABLE IF NOT EXISTS `seis-732-david.wf_raw.storms_2024_capture` (
  snapshot_id STRING NOT NULL,
  captured_at TIMESTAMP NOT NULL,
  source_table STRING NOT NULL,
  event_id STRING,
  state_fips_code STRING,
  event_type STRING,
  cz_type STRING,
  cz_fips_code STRING,
  cz_name STRING,
  event_begin_time DATETIME,
  event_end_time DATETIME,
  location_index STRING
)
CLUSTER BY snapshot_id
OPTIONS(description = 'Immutable full annual nine-field source captures; one row per source row per snapshot, including repeated locations.');

CREATE TABLE IF NOT EXISTS `seis-732-david.wf_curated.dim_snapshot` (
  snapshot_id STRING NOT NULL,
  captured_at TIMESTAMP NOT NULL,
  source_table STRING NOT NULL,
  scope_version STRING NOT NULL,
  transform_version STRING NOT NULL,
  publication_status STRING NOT NULL,
  raw_row_count INT64 NOT NULL,
  curated_event_count INT64,
  curated_at TIMESTAMP
)
OPTIONS(description = 'Capture registry: raw_ready then curated_ready in P2. Published status is reserved for validated P3 Serving.');

ASSERT (
  SELECT COUNT(*) = 0 FROM `seis-732-david.wf_curated.dim_snapshot`
  WHERE snapshot_id = v_snapshot_id
) AS 'This capture ID already exists. Reuse its Raw data downstream; do not ingest it again.';
ASSERT (
  SELECT COUNT(*) = 0 FROM `seis-732-david.wf_raw.storms_2024_capture`
  WHERE snapshot_id = v_snapshot_id
) AS 'Raw rows already exist for this capture ID; investigate before any new write.';

-- SOURCE SELECT: inspect its estimate separately before executing this script.
-- All annual rows are retained so later checks can inspect every occurrence of
-- an eligible ID, including conflicting occurrences outside the target scope.
SET v_captured_at = CURRENT_TIMESTAMP();
CREATE TEMP TABLE captured_source AS
SELECT event_id, state_fips_code, event_type, cz_type, cz_fips_code, cz_name,
       event_begin_time, event_end_time, location_index
FROM `bigquery-public-data.noaa_historic_severe_storms.storms_2024`;

ASSERT (SELECT COUNT(*) > 0 FROM captured_source)
  AS 'An empty annual capture is unexpected for this P2 build; investigate it.';

-- The Raw rows and their completed-capture registry entry commit together.
-- With session mode OFF, an unhandled error rolls this transaction back.
BEGIN TRANSACTION;

INSERT INTO `seis-732-david.wf_raw.storms_2024_capture`
  (snapshot_id, captured_at, source_table, event_id, state_fips_code, event_type,
   cz_type, cz_fips_code, cz_name, event_begin_time, event_end_time, location_index)
SELECT v_snapshot_id, v_captured_at, v_source_table, event_id, state_fips_code,
       event_type, cz_type, cz_fips_code, cz_name, event_begin_time,
       event_end_time, location_index
FROM captured_source;

INSERT INTO `seis-732-david.wf_curated.dim_snapshot`
  (snapshot_id, captured_at, source_table, scope_version, transform_version,
   publication_status, raw_row_count, curated_event_count, curated_at)
SELECT v_snapshot_id, v_captured_at, v_source_table, v_scope_version,
       v_transform_version, 'raw_ready', COUNT(*), NULL, NULL
FROM captured_source;

ASSERT (
  SELECT COUNT(*) = (SELECT COUNT(*) FROM captured_source)
  FROM `seis-732-david.wf_raw.storms_2024_capture`
  WHERE snapshot_id = v_snapshot_id
) AS 'Persisted Raw count must equal the captured source count.';

COMMIT TRANSACTION;

-- Save this compact result and the parent job ID in docs/p2-build.md.
SELECT s.snapshot_id, s.captured_at, s.source_table, s.scope_version,
       s.transform_version, s.publication_status, s.raw_row_count,
       COUNT(DISTINCT NULLIF(TRIM(r.event_id), '')) AS annual_distinct_event_ids
FROM `seis-732-david.wf_curated.dim_snapshot` AS s
JOIN `seis-732-david.wf_raw.storms_2024_capture` AS r USING (snapshot_id)
WHERE s.snapshot_id = v_snapshot_id
GROUP BY s.snapshot_id, s.captured_at, s.source_table, s.scope_version,
         s.transform_version, s.publication_status, s.raw_row_count;
