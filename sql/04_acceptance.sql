-- P2: independent acceptance checks for one retained Raw -> Curated capture.
-- GoogleSQL; run this entire script in project seis-732-david, location US.
-- Use the SAME snapshot_id as 02_ingest.sql and 03_curate.sql.
-- Set Maximum bytes billed in the client/UI to 1073741824 (or a lower limit).
-- This script creates temporary tables only. It never publishes a capture.
-- Preserve the result sets and job ID in docs/p2-build.md after actual execution.
-- No result is implied by this SQL's existence or by the October P0 counts.

DECLARE v_snapshot_id STRING DEFAULT 'p2_20261201_01';

-- Derive the expected population directly from the retained Raw input. Do not
-- reread the changing public source, depend on the Curated transformation's
-- temporary output, or assume that the P0 total of 809 is still current.
CREATE TEMP TABLE raw_scope AS
WITH normalized AS (
  SELECT
    snapshot_id,
    captured_at,
    source_table,
    NULLIF(TRIM(event_id), '') AS event_id,
    SAFE_CAST(state_fips_code AS INT64) AS state_fips,
    NULLIF(UPPER(TRIM(cz_type)), '') AS county_or_zone,
    NULLIF(TRIM(cz_fips_code), '') AS county_code,
    SAFE_CAST(cz_fips_code AS INT64) AS county_number,
    NULLIF(UPPER(TRIM(cz_name)), '') AS county_name,
    NULLIF(LOWER(TRIM(event_type)), '') AS hazard,
    event_begin_time
  FROM `seis-732-david.wf_raw.storms_2024_capture`
  WHERE snapshot_id = v_snapshot_id
)
SELECT *,
  CASE
    WHEN state_fips != 27 OR county_or_zone != 'C'
      OR hazard NOT IN ('hail', 'thunderstorm wind', 'tornado', 'flash flood')
      THEN 'out_of_scope'
    WHEN state_fips IS NULL OR county_or_zone IS NULL OR hazard IS NULL
      THEN 'indeterminate'
    ELSE 'eligible'
  END AS scope_status,
  CASE
    WHEN REGEXP_CONTAINS(county_code, r'^[0-9]{1,3}$')
      AND county_number BETWEEN 1 AND 999
      THEN FORMAT('%02d%03d', state_fips, county_number)
  END AS county_fips,
  DATE(event_begin_time) AS event_date
FROM normalized;

CREATE TEMP TABLE expected_events AS
SELECT event_id, county_fips, hazard, event_date, COUNT(*) AS source_row_count
FROM raw_scope
WHERE scope_status = 'eligible'
GROUP BY event_id, county_fips, hazard, event_date;

-- All annual rows for any eligible ID must agree on the reporting assignment.
-- This catches an ID with a target row plus an inconsistent out-of-scope row.
CREATE TEMP TABLE raw_event_conflicts AS
SELECT r.event_id
FROM raw_scope AS r
WHERE r.event_id IN (
  SELECT event_id FROM expected_events WHERE event_id IS NOT NULL
)
GROUP BY r.event_id
HAVING COUNTIF(r.scope_status != 'eligible') > 0
  OR COUNT(DISTINCT TO_JSON_STRING(STRUCT(
    r.state_fips, r.county_or_zone, r.county_number,
    r.hazard, r.event_begin_time
  ))) != 1;

CREATE TEMP TABLE selected_facts AS
SELECT *
FROM `seis-732-david.wf_curated.fact_event_snapshot`
WHERE snapshot_id = v_snapshot_id;

-- Deliberate LEFT JOINs make missing matches visible. Joining every dimension
-- also exposes fanout; checking only source IDs would not establish this.
CREATE TEMP TABLE joined_facts AS
SELECT
  f.*,
  s.snapshot_id AS matched_snapshot_id,
  c.county_key AS matched_county_key,
  h.hazard_key AS matched_hazard_key,
  d.date_key AS matched_date_key,
  c.county_fips,
  c.county_name,
  h.hazard,
  d.calendar_date AS event_date,
  d.calendar_year,
  d.month_number
FROM selected_facts AS f
LEFT JOIN `seis-732-david.wf_curated.dim_snapshot` AS s
  ON s.snapshot_id = f.snapshot_id
LEFT JOIN `seis-732-david.wf_curated.dim_county` AS c
  ON c.county_key = f.county_key
LEFT JOIN `seis-732-david.wf_curated.dim_hazard` AS h
  ON h.hazard_key = f.hazard_key
LEFT JOIN `seis-732-david.wf_curated.dim_date` AS d
  ON d.date_key = f.date_key;

CREATE TEMP TABLE event_differences AS
SELECT COALESCE(e.event_id, a.event_id) AS event_id
FROM expected_events AS e
FULL OUTER JOIN joined_facts AS a ON e.event_id = a.event_id
WHERE e.event_id IS NULL OR a.event_id IS NULL
  OR e.county_fips IS DISTINCT FROM a.county_fips
  OR e.hazard IS DISTINCT FROM a.hazard
  OR e.event_date IS DISTINCT FROM a.event_date
  OR e.source_row_count IS DISTINCT FROM a.source_row_count;

-- Compare the audience-relevant groups as well as global totals. A county
-- swap can preserve a grand total while changing the answer to the question.
CREATE TEMP TABLE group_reconciliation AS
WITH expected AS (
  SELECT county_fips, hazard, EXTRACT(MONTH FROM event_date) AS month_number,
    COUNT(*) AS expected_events
  FROM expected_events
  GROUP BY county_fips, hazard, month_number
), actual AS (
  SELECT county_fips, hazard, month_number, SUM(event_count) AS actual_events
  FROM joined_facts
  GROUP BY county_fips, hazard, month_number
)
SELECT
  COALESCE(e.county_fips, a.county_fips) AS county_fips,
  COALESCE(e.hazard, a.hazard) AS hazard,
  COALESCE(e.month_number, a.month_number) AS month_number,
  COALESCE(e.expected_events, 0) AS expected_events,
  COALESCE(a.actual_events, 0) AS actual_events
FROM expected AS e
FULL OUTER JOIN actual AS a
  ON e.county_fips = a.county_fips
  AND e.hazard = a.hazard
  AND e.month_number = a.month_number;

-- CHECK 1: Curated grain, relationships, metadata and measure integrity.
-- CHECK 2: independent Raw population, membership and audience reconciliation.
-- Each metric below is a violation count; the expected result for each is 0.
CREATE TEMP TABLE acceptance_metrics AS
SELECT 'C1' AS check_id, 'snapshot_registry_cardinality' AS metric,
  IF((SELECT COUNT(*) FROM `seis-732-david.wf_curated.dim_snapshot`
      WHERE snapshot_id = v_snapshot_id) = 1, 0, 1) AS violations
UNION ALL
SELECT 'C1', 'snapshot_registry_attributes_or_counts', COUNT(*)
FROM `seis-732-david.wf_curated.dim_snapshot`
WHERE snapshot_id = v_snapshot_id AND (
  captured_at IS NULL OR source_table IS DISTINCT FROM
    'bigquery-public-data.noaa_historic_severe_storms.storms_2024'
  OR scope_version IS DISTINCT FROM 'mn_2024_county_four_hazards_v1'
  OR transform_version IS DISTINCT FROM 'wf_event_v1'
  OR publication_status IS NULL
  OR publication_status NOT IN ('curated_ready', 'published')
  OR curated_at IS NULL
  OR raw_row_count IS DISTINCT FROM (SELECT COUNT(*) FROM raw_scope)
  OR curated_event_count IS DISTINCT FROM (SELECT COUNT(*) FROM selected_facts)
)
UNION ALL
SELECT 'C1', 'raw_capture_metadata_mismatches', COUNT(*)
FROM raw_scope AS r
LEFT JOIN `seis-732-david.wf_curated.dim_snapshot` AS s
  ON s.snapshot_id = r.snapshot_id
WHERE r.captured_at IS NULL OR r.captured_at IS DISTINCT FROM s.captured_at
  OR r.source_table IS DISTINCT FROM s.source_table
UNION ALL
SELECT 'C1', 'invalid_fact_keys_or_measures', COUNT(*)
FROM selected_facts
WHERE NULLIF(TRIM(event_id), '') IS NULL OR event_id != TRIM(event_id)
  OR county_key IS NULL OR hazard_key IS NULL OR date_key IS NULL
  OR event_count IS DISTINCT FROM 1
  OR source_row_count IS NULL OR source_row_count < 1
UNION ALL
SELECT 'C1', 'duplicate_fact_key_groups', COUNT(*)
FROM (SELECT snapshot_id, event_id FROM selected_facts
  GROUP BY snapshot_id, event_id HAVING COUNT(*) != 1)
UNION ALL
SELECT 'C1', 'duplicate_dimension_key_groups',
  (SELECT COUNT(*) FROM (SELECT county_key
    FROM `seis-732-david.wf_curated.dim_county`
    GROUP BY county_key HAVING COUNT(*) != 1))
  + (SELECT COUNT(*) FROM (SELECT hazard_key
    FROM `seis-732-david.wf_curated.dim_hazard`
    GROUP BY hazard_key HAVING COUNT(*) != 1))
  + (SELECT COUNT(*) FROM (SELECT date_key
    FROM `seis-732-david.wf_curated.dim_date`
    GROUP BY date_key HAVING COUNT(*) != 1))
UNION ALL
SELECT 'C1', 'duplicate_dimension_business_key_groups',
  (SELECT COUNT(*) FROM (SELECT county_fips
    FROM `seis-732-david.wf_curated.dim_county`
    GROUP BY county_fips HAVING COUNT(*) != 1))
  + (SELECT COUNT(*) FROM (SELECT hazard
    FROM `seis-732-david.wf_curated.dim_hazard`
    GROUP BY hazard HAVING COUNT(*) != 1))
  + (SELECT COUNT(*) FROM (SELECT calendar_date
    FROM `seis-732-david.wf_curated.dim_date`
    GROUP BY calendar_date HAVING COUNT(*) != 1))
UNION ALL
SELECT 'C1', 'invalid_dimension_attributes',
  (SELECT COUNT(*) FROM `seis-732-david.wf_curated.dim_county`
    WHERE NULLIF(TRIM(county_key), '') IS NULL
      OR county_fips IS NULL OR NOT REGEXP_CONTAINS(county_fips, r'^27[0-9]{3}$')
      OR SAFE_CAST(SUBSTR(county_fips, 3) AS INT64) NOT BETWEEN 1 AND 999
      OR NULLIF(TRIM(county_name), '') IS NULL)
  + (SELECT COUNT(*) FROM `seis-732-david.wf_curated.dim_hazard`
    WHERE hazard_key IS NULL OR hazard IS NULL OR hazard_key IS DISTINCT FROM
      CASE hazard WHEN 'hail' THEN 1 WHEN 'thunderstorm wind' THEN 2
        WHEN 'tornado' THEN 3 WHEN 'flash flood' THEN 4 END)
  + (SELECT COUNT(*) FROM `seis-732-david.wf_curated.dim_date`
    WHERE calendar_date IS NULL OR date_key IS NULL
      OR date_key IS DISTINCT FROM CAST(FORMAT_DATE('%Y%m%d', calendar_date) AS INT64)
      OR calendar_year IS DISTINCT FROM EXTRACT(YEAR FROM calendar_date)
      OR month_number IS DISTINCT FROM EXTRACT(MONTH FROM calendar_date)
      OR month_name IS DISTINCT FROM FORMAT_DATE('%B', calendar_date))
UNION ALL
SELECT 'C1', 'missing_dimension_matches_or_non2024_facts', COUNT(*)
FROM joined_facts
WHERE matched_snapshot_id IS NULL OR matched_county_key IS NULL
  OR matched_hazard_key IS NULL OR matched_date_key IS NULL
  OR calendar_year IS DISTINCT FROM 2024
UNION ALL
SELECT 'C1', 'dimension_join_row_count_difference',
  ABS((SELECT COUNT(*) FROM joined_facts) - (SELECT COUNT(*) FROM selected_facts))
UNION ALL
SELECT 'C2', 'indeterminate_raw_eligibility', COUNT(*)
FROM raw_scope WHERE scope_status = 'indeterminate'
UNION ALL
SELECT 'C2', 'empty_eligible_population',
  IF((SELECT COUNT(*) FROM expected_events) > 0, 0, 1)
UNION ALL
SELECT 'C2', 'invalid_eligible_raw_records', COUNT(*)
FROM raw_scope WHERE scope_status = 'eligible' AND (
  event_id IS NULL OR county_fips IS NULL OR county_name IS NULL
  OR event_begin_time IS NULL OR EXTRACT(YEAR FROM event_begin_time) != 2024
)
UNION ALL
SELECT 'C2', 'conflicting_annual_assignments_for_eligible_ids', COUNT(*)
FROM raw_event_conflicts
UNION ALL
SELECT 'C2', 'conflicting_county_labels_in_capture', COUNT(*)
FROM (SELECT county_fips FROM raw_scope WHERE scope_status = 'eligible'
  GROUP BY county_fips HAVING COUNT(DISTINCT county_name) > 1)
UNION ALL
SELECT 'C2', 'event_membership_assignment_or_source_count_differences', COUNT(*)
FROM event_differences
UNION ALL
SELECT 'C2', 'county_hazard_month_count_differences', COUNT(*)
FROM group_reconciliation WHERE expected_events != actual_events;

-- Result set A: the two acceptance-check outcomes to transcribe into the note.
SELECT v_snapshot_id AS snapshot_id, check_id,
  IF(check_id = 'C1', 'Curated grain and relationships',
    'Independent Raw-to-Curated reconciliation') AS acceptance_check,
  0 AS expected_violations, SUM(violations) AS observed_violations,
  IF(SUM(violations) = 0, 'PASS', 'FAIL') AS outcome
FROM acceptance_metrics
GROUP BY check_id
ORDER BY check_id;

-- Result set B: diagnostic details. These are not additional required checks;
-- they explain exactly why either of the two check families passes or fails.
SELECT * FROM acceptance_metrics ORDER BY check_id, metric;

-- Result set C: aggregate differences, if any; no event-level source extract.
SELECT *, actual_events - expected_events AS count_difference
FROM group_reconciliation WHERE expected_events != actual_events
ORDER BY county_fips, hazard, month_number;

-- Emit diagnostics before failing. A failed ASSERT is not a passing P2 run.
ASSERT (SELECT SUM(violations) FROM acceptance_metrics WHERE check_id = 'C1') = 0
  AS 'C1 failed: inspect Curated grain, dimension relationships and capture metadata.';
ASSERT (SELECT SUM(violations) FROM acceptance_metrics WHERE check_id = 'C2') = 0
  AS 'C2 failed: inspect Raw eligibility, event assignments and county/month differences.';

-- Result set D: a report-shaped preview for the P1 county-ranking question.
-- It is for this explicit capture, not a published/current Serving view.
WITH county_totals AS (
  SELECT county_fips, county_name, hazard, SUM(event_count) AS reported_events
  FROM joined_facts
  GROUP BY county_fips, county_name, hazard
)
SELECT v_snapshot_id AS snapshot_id, county_fips, county_name, hazard,
  reported_events,
  RANK() OVER (PARTITION BY hazard ORDER BY reported_events DESC) AS county_rank
FROM county_totals
QUALIFY county_rank <= 5
ORDER BY hazard, county_rank, county_fips;

-- Result set E: compact build counts and the event_id -> event_count trace.
-- It records the live selected capture, with no fixed historical row target.
SELECT
  v_snapshot_id AS snapshot_id,
  (SELECT COUNT(*) FROM raw_scope) AS raw_annual_rows,
  (SELECT COUNTIF(scope_status = 'out_of_scope') FROM raw_scope) AS excluded_scope_rows,
  (SELECT COUNTIF(scope_status = 'indeterminate') FROM raw_scope) AS indeterminate_rows,
  (SELECT COUNTIF(scope_status = 'eligible') FROM raw_scope) AS eligible_raw_rows,
  (SELECT COUNT(DISTINCT event_id) FROM expected_events) AS eligible_distinct_event_ids,
  (SELECT COUNT(*) FROM selected_facts) AS curated_event_rows,
  (SELECT COUNT(*) FROM joined_facts) AS joined_event_rows,
  (SELECT COALESCE(SUM(event_count), 0) FROM selected_facts) AS curated_event_measure,
  (SELECT COALESCE(SUM(source_row_count), 0) FROM selected_facts) AS traced_source_row_count,
  (SELECT COUNTIF(source_row_count > 1) FROM expected_events) AS repeated_event_id_groups,
  (SELECT COALESCE(SUM(source_row_count - 1), 0) FROM expected_events)
    AS additional_source_row_occurrences,
  (SELECT COUNT(DISTINCT county_fips) FROM expected_events) AS represented_counties,
  (SELECT COUNT(DISTINCT hazard) FROM expected_events) AS represented_hazards,
  (SELECT COUNT(DISTINCT EXTRACT(MONTH FROM event_date)) FROM expected_events)
    AS represented_months,
  (SELECT SUM(violations) FROM acceptance_metrics WHERE check_id = 'C1') AS c1_violations,
  (SELECT SUM(violations) FROM acceptance_metrics WHERE check_id = 'C2') AS c2_violations;
