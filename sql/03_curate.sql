-- P2 / GoogleSQL: validate the retained capture, then build the P1 star schema.
-- Run whole script after 02 in seis-732-david / US, session mode OFF.
-- Configure Maximum bytes billed = 1073741824 in the client/UI.
-- Use one operator at a time and the SAME capture ID as 02 and 04.
-- No public-source reread, arbitrary conflict resolution, or capture replacement.

DECLARE v_snapshot_id STRING DEFAULT 'p2_20261201_01';

ASSERT (
  SELECT COUNT(*) = 1
  FROM `seis-732-david.wf_curated.dim_snapshot`
  WHERE snapshot_id = v_snapshot_id
) AS 'Exactly one registry entry must identify the requested capture.';
ASSERT (
  SELECT publication_status = 'raw_ready'
    AND source_table = 'bigquery-public-data.noaa_historic_severe_storms.storms_2024'
    AND scope_version = 'mn_2024_county_four_hazards_v1'
    AND transform_version = 'wf_event_v1'
  FROM `seis-732-david.wf_curated.dim_snapshot`
  WHERE snapshot_id = v_snapshot_id
) AS 'Only a compatible raw_ready capture may be curated; completed captures are preserved.';
ASSERT (
  SELECT COUNT(*) = (
    SELECT raw_row_count FROM `seis-732-david.wf_curated.dim_snapshot`
    WHERE snapshot_id = v_snapshot_id
  )
  FROM `seis-732-david.wf_raw.storms_2024_capture`
  WHERE snapshot_id = v_snapshot_id
) AS 'Raw count must match the capture registry before transformation.';
ASSERT (NOT EXISTS (
  SELECT 1
  FROM `seis-732-david.wf_raw.storms_2024_capture` AS r
  JOIN `seis-732-david.wf_curated.dim_snapshot` AS s USING (snapshot_id)
  WHERE r.snapshot_id = v_snapshot_id
    AND (r.captured_at IS DISTINCT FROM s.captured_at
      OR r.source_table IS DISTINCT FROM s.source_table)
)) AS 'Raw capture provenance must match its registry before transformation.';

CREATE TEMP TABLE normalized_rows AS
WITH normalized AS (
  SELECT NULLIF(TRIM(event_id), '') AS event_id,
         SAFE_CAST(state_fips_code AS INT64) AS state_fips,
         NULLIF(UPPER(TRIM(cz_type)), '') AS county_or_zone,
         NULLIF(TRIM(cz_fips_code), '') AS county_code,
         SAFE_CAST(cz_fips_code AS INT64) AS county_number,
         NULLIF(UPPER(TRIM(cz_name)), '') AS county_name,
         NULLIF(LOWER(TRIM(event_type)), '') AS hazard,
         event_begin_time, event_end_time, location_index
  FROM `seis-732-david.wf_raw.storms_2024_capture`
  WHERE snapshot_id = v_snapshot_id
)
SELECT *, state_fips = 27 AND county_or_zone = 'C'
  AND hazard IN ('hail', 'thunderstorm wind', 'tornado', 'flash flood') AS is_target
FROM normalized;

-- SQL three-valued logic: a known outside-scope field makes is_target FALSE.
-- Only otherwise unresolved eligibility is NULL and blocks this path. Missing
-- fields on a definitely outside-scope row remain Raw diagnostics, not a reason
-- to discard the row or prevent an unrelated Minnesota result.
CREATE TEMP TABLE target_rows AS
SELECT * FROM normalized_rows WHERE is_target;

CREATE TEMP TABLE annual_event_checks AS
SELECT n.event_id,
       COUNT(DISTINCT TO_JSON_STRING(STRUCT(
         n.state_fips, n.county_or_zone, n.county_number,
         n.hazard, n.event_begin_time
       ))) AS assignment_versions
FROM normalized_rows AS n
JOIN (SELECT DISTINCT event_id FROM target_rows WHERE event_id IS NOT NULL) AS e
  USING (event_id)
GROUP BY n.event_id;

CREATE TEMP TABLE county_label_checks AS
SELECT county_number, COUNT(DISTINCT county_name) AS label_versions
FROM target_rows GROUP BY county_number;

-- Inspect this aggregate child-job result if an assertion below stops the build.
CREATE TEMP TABLE build_gates AS
SELECT
  (SELECT COUNT(*) FROM normalized_rows) AS raw_rows,
  (SELECT COUNTIF(is_target IS FALSE) FROM normalized_rows) AS outside_scope_rows,
  (SELECT COUNTIF(is_target IS NULL) FROM normalized_rows) AS indeterminate_scope_rows,
  COUNT(*) AS eligible_source_rows,
  COUNT(DISTINCT event_id) AS eligible_event_ids,
  COUNTIF(event_id IS NULL) AS missing_event_id_rows,
  COUNTIF(county_code IS NULL
    OR NOT REGEXP_CONTAINS(county_code, r'^[0-9]{1,3}$')
    OR county_number IS NULL OR county_number NOT BETWEEN 1 AND 999)
    AS invalid_county_code_rows,
  COUNTIF(county_name IS NULL) AS missing_county_name_rows,
  COUNTIF(event_begin_time IS NULL OR EXTRACT(YEAR FROM event_begin_time) != 2024)
    AS invalid_begin_date_rows,
  (SELECT COUNTIF(assignment_versions != 1) FROM annual_event_checks)
    AS conflicting_event_ids,
  (SELECT COUNTIF(label_versions != 1) FROM county_label_checks)
    AS conflicting_county_labels
FROM target_rows;

SELECT * FROM build_gates;

ASSERT (SELECT eligible_source_rows > 0 FROM build_gates)
  AS 'This P2 demonstration needs a nonempty target population; investigate an empty result.';
ASSERT (SELECT indeterminate_scope_rows = 0 FROM build_gates)
  AS 'Some annual rows have unresolved eligibility; inspect and document a treatment.';
ASSERT (
  SELECT missing_event_id_rows = 0 AND invalid_county_code_rows = 0
    AND missing_county_name_rows = 0 AND invalid_begin_date_rows = 0
  FROM build_gates
) AS 'Eligible rows contain invalid required fields; do not silently drop them.';
ASSERT (SELECT conflicting_event_ids = 0 FROM build_gates)
  AS 'An eligible event has conflicting assignments across annual Raw rows.';
ASSERT (SELECT conflicting_county_labels = 0 FROM build_gates)
  AS 'A county code has conflicting canonical labels in this capture; resolve explicitly.';

-- MIN is used ONLY AFTER consistency has been proved. Repeated source rows
-- collapse into source_row_count; they never become additional event facts.
CREATE TEMP TABLE events AS
SELECT event_id,
       FORMAT('%02d%03d', MIN(state_fips), MIN(county_number)) AS county_fips,
       MIN(county_name) AS county_name,
       MIN(hazard) AS hazard,
       DATE(MIN(event_begin_time)) AS begin_date,
       COUNT(*) AS source_row_count
FROM target_rows GROUP BY event_id;

CREATE TEMP TABLE capture_counties AS
SELECT DISTINCT TO_HEX(SHA256(CONCAT('county:', county_fips))) AS county_key,
       county_fips, county_name
FROM events;
CREATE TEMP TABLE fixed_hazards AS
SELECT 1 AS hazard_key, 'hail' AS hazard UNION ALL
SELECT 2, 'thunderstorm wind' UNION ALL
SELECT 3, 'tornado' UNION ALL
SELECT 4, 'flash flood';
CREATE TEMP TABLE calendar_2024 AS
SELECT CAST(FORMAT_DATE('%Y%m%d', calendar_date) AS INT64) AS date_key,
       calendar_date, EXTRACT(YEAR FROM calendar_date) AS calendar_year,
       EXTRACT(MONTH FROM calendar_date) AS month_number,
       FORMAT_DATE('%B', calendar_date) AS month_name
FROM UNNEST(GENERATE_DATE_ARRAY(DATE '2024-01-01', DATE '2024-12-31')) AS calendar_date;

-- Permanent DDL outside the DML transaction; existing objects are preserved.
CREATE TABLE IF NOT EXISTS `seis-732-david.wf_curated.dim_county` (
  county_key STRING NOT NULL, county_fips STRING NOT NULL, county_name STRING NOT NULL
);
CREATE TABLE IF NOT EXISTS `seis-732-david.wf_curated.dim_hazard` (
  hazard_key INT64 NOT NULL, hazard STRING NOT NULL
);
CREATE TABLE IF NOT EXISTS `seis-732-david.wf_curated.dim_date` (
  date_key INT64 NOT NULL, calendar_date DATE NOT NULL, calendar_year INT64 NOT NULL,
  month_number INT64 NOT NULL, month_name STRING NOT NULL
);
CREATE TABLE IF NOT EXISTS `seis-732-david.wf_curated.fact_event_snapshot` (
  snapshot_id STRING NOT NULL, event_id STRING NOT NULL,
  county_key STRING NOT NULL, hazard_key INT64 NOT NULL, date_key INT64 NOT NULL,
  event_count INT64 NOT NULL, source_row_count INT64 NOT NULL
)
CLUSTER BY snapshot_id, county_key, hazard_key
OPTIONS(description = 'One eligible reported event per complete source capture. Sum event_count only within one snapshot.');

ASSERT (
  SELECT COUNT(*) = 0 FROM `seis-732-david.wf_curated.fact_event_snapshot`
  WHERE snapshot_id = v_snapshot_id
) AS 'Facts already exist for this ID; completed or partial captures must not be overwritten.';

-- Reject conflicting existing dimension mappings instead of changing identity.
ASSERT (NOT EXISTS (
  SELECT 1 FROM `seis-732-david.wf_curated.dim_county` AS d
  JOIN capture_counties AS c
    ON d.county_key = c.county_key OR d.county_fips = c.county_fips
  WHERE d.county_key != c.county_key OR d.county_fips != c.county_fips
)) AS 'Existing county key/business-key mappings conflict with this model version.';
ASSERT (NOT EXISTS (
  SELECT 1 FROM `seis-732-david.wf_curated.dim_hazard` AS d
  JOIN fixed_hazards AS h ON d.hazard_key = h.hazard_key OR d.hazard = h.hazard
  WHERE d.hazard_key != h.hazard_key OR d.hazard != h.hazard
)) AS 'Existing hazard keys conflict with the fixed hazard definitions.';
ASSERT (NOT EXISTS (
  SELECT 1 FROM `seis-732-david.wf_curated.dim_date` AS d
  JOIN calendar_2024 AS c ON d.date_key = c.date_key OR d.calendar_date = c.calendar_date
  WHERE d.date_key != c.date_key OR d.calendar_date != c.calendar_date
    OR d.calendar_year != c.calendar_year OR d.month_number != c.month_number
    OR d.month_name != c.month_name
)) AS 'Existing date keys or calendar attributes conflict with the 2024 calendar.';

BEGIN TRANSACTION;

-- Stable deterministic surrogate; a later captured spelling can update the
-- display label (P1 Type 1). It cannot change the county identity of old facts.
MERGE `seis-732-david.wf_curated.dim_county` AS d
USING capture_counties AS c ON d.county_key = c.county_key
WHEN MATCHED THEN UPDATE SET county_name = c.county_name
WHEN NOT MATCHED THEN INSERT (county_key, county_fips, county_name)
  VALUES (c.county_key, c.county_fips, c.county_name);

MERGE `seis-732-david.wf_curated.dim_hazard` AS d
USING fixed_hazards AS h ON d.hazard_key = h.hazard_key
WHEN NOT MATCHED THEN INSERT (hazard_key, hazard) VALUES (h.hazard_key, h.hazard);

MERGE `seis-732-david.wf_curated.dim_date` AS d
USING calendar_2024 AS c ON d.date_key = c.date_key
WHEN NOT MATCHED THEN INSERT
  (date_key, calendar_date, calendar_year, month_number, month_name)
  VALUES (c.date_key, c.calendar_date, c.calendar_year, c.month_number, c.month_name);

INSERT INTO `seis-732-david.wf_curated.fact_event_snapshot`
  (snapshot_id, event_id, county_key, hazard_key, date_key, event_count, source_row_count)
SELECT v_snapshot_id, e.event_id, c.county_key, h.hazard_key,
       d.date_key, 1, e.source_row_count
FROM events AS e
JOIN `seis-732-david.wf_curated.dim_county` AS c USING (county_fips)
JOIN `seis-732-david.wf_curated.dim_hazard` AS h USING (hazard)
JOIN `seis-732-david.wf_curated.dim_date` AS d ON d.calendar_date = e.begin_date;

ASSERT (
  SELECT COUNT(*) = (SELECT COUNT(*) FROM events)
    AND COUNT(*) = COUNT(DISTINCT event_id)
  FROM `seis-732-david.wf_curated.fact_event_snapshot`
  WHERE snapshot_id = v_snapshot_id
) AS 'Dimension joins must yield exactly one fact per eligible event.';

UPDATE `seis-732-david.wf_curated.dim_snapshot`
SET publication_status = 'curated_ready',
    curated_event_count = (SELECT COUNT(*) FROM events),
    curated_at = CURRENT_TIMESTAMP()
WHERE snapshot_id = v_snapshot_id;

COMMIT TRANSACTION;

-- Save this summary and the build_gates result. Run 04 before claiming acceptance.
SELECT s.snapshot_id, s.publication_status, s.raw_row_count,
       g.outside_scope_rows, g.eligible_source_rows, s.curated_event_count,
       g.eligible_source_rows - s.curated_event_count AS additional_source_row_occurrences,
       (SELECT COUNTIF(source_row_count > 1) FROM events) AS repeated_event_ids,
       (SELECT COUNT(*) FROM capture_counties) AS represented_counties,
       s.curated_at
FROM `seis-732-david.wf_curated.dim_snapshot` AS s CROSS JOIN build_gates AS g
WHERE s.snapshot_id = v_snapshot_id;
