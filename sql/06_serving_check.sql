-- P3 / GoogleSQL: independent Raw -> Serving report check for ONE capture.
-- Run after 04_acceptance.sql and 05_serving.sql. Project seis-732-david / US.
-- Set Maximum bytes billed = 1073741824 in the client/UI; session mode OFF.
-- The expected measure reads retained Raw, not Curated facts or Serving logic.
-- The P2 checks remain required: they validate malformed input, event conflicts,
-- dimension relationships, and capture provenance before this report check.
-- This script does not publish a capture. Preserve its observed results.

DECLARE v_snapshot_id STRING DEFAULT 'p2_20261201_01';

CREATE TEMP TABLE p3_raw_events AS
SELECT DISTINCT NULLIF(TRIM(event_id), '') AS event_id,
       FORMAT('%02d%03d', SAFE_CAST(state_fips_code AS INT64),
              SAFE_CAST(cz_fips_code AS INT64)) AS county_fips,
       LOWER(TRIM(event_type)) AS hazard,
       EXTRACT(MONTH FROM event_begin_time) AS month_number
FROM `seis-732-david.wf_raw.storms_2024_capture`
WHERE snapshot_id = v_snapshot_id
  AND SAFE_CAST(state_fips_code AS INT64) = 27
  AND UPPER(TRIM(cz_type)) = 'C'
  AND LOWER(TRIM(event_type)) IN ('hail', 'thunderstorm wind', 'tornado', 'flash flood');

-- Each ID must already have one validated county/hazard/date assignment from 04.
ASSERT (SELECT COUNT(*) = COUNT(DISTINCT event_id) AND COUNT(*) > 0
        FROM p3_raw_events)
  AS 'Run the P2 checks first: expected events need unique nonblank IDs.';

-- An independent complete grid catches missing zero months as well as incorrect
-- positive counts. Hazard names and months do not come from Curated dimensions.
CREATE TEMP TABLE p3_expected_monthly AS
WITH counties AS (
  SELECT DISTINCT county_fips FROM p3_raw_events
), counts AS (
  SELECT county_fips, hazard, month_number,
         COUNT(DISTINCT event_id) AS expected_events
  FROM p3_raw_events GROUP BY county_fips, hazard, month_number
)
SELECT c.county_fips, h AS hazard, m AS month_number,
       COALESCE(n.expected_events, 0) AS expected_events
FROM counties AS c
CROSS JOIN UNNEST(['hail', 'thunderstorm wind', 'tornado', 'flash flood']) AS h
CROSS JOIN UNNEST(GENERATE_ARRAY(1, 12)) AS m
LEFT JOIN counts AS n
  ON c.county_fips = n.county_fips AND h = n.hazard AND m = n.month_number;

CREATE TEMP TABLE p3_actual_monthly AS
SELECT county_fips, hazard, month_number, reported_events, calendar_year
FROM `seis-732-david.wf_serving.v_county_hazard_month`
WHERE snapshot_id = v_snapshot_id;

CREATE TEMP TABLE p3_monthly_differences AS
SELECT COALESCE(e.county_fips, a.county_fips) AS county_fips,
       COALESCE(e.hazard, a.hazard) AS hazard,
       COALESCE(e.month_number, a.month_number) AS month_number,
       e.expected_events, a.reported_events AS observed_events
FROM p3_expected_monthly AS e
FULL OUTER JOIN p3_actual_monthly AS a
  ON e.county_fips = a.county_fips AND e.hazard = a.hazard
  AND e.month_number = a.month_number
WHERE e.county_fips IS NULL OR a.county_fips IS NULL
  OR a.calendar_year IS DISTINCT FROM 2024
  OR e.expected_events IS DISTINCT FROM a.reported_events;

CREATE TEMP TABLE p3_expected_annual AS
WITH annual AS (
  SELECT county_fips, hazard, SUM(expected_events) AS expected_events
  FROM p3_expected_monthly GROUP BY county_fips, hazard
)
SELECT *, RANK() OVER (
  PARTITION BY hazard ORDER BY expected_events DESC
) AS expected_rank FROM annual;

CREATE TEMP TABLE p3_annual_differences AS
SELECT COALESCE(e.county_fips, a.county_fips) AS county_fips,
       COALESCE(e.hazard, a.hazard) AS hazard,
       e.expected_events, a.reported_events AS observed_events,
       e.expected_rank, a.county_rank AS observed_rank
FROM p3_expected_annual AS e
FULL OUTER JOIN (
  SELECT county_fips, hazard, reported_events, county_rank, calendar_year
  FROM `seis-732-david.wf_serving.v_county_hazard_rank`
  WHERE snapshot_id = v_snapshot_id
) AS a ON e.county_fips = a.county_fips AND e.hazard = a.hazard
WHERE e.county_fips IS NULL OR a.county_fips IS NULL
  OR a.calendar_year IS DISTINCT FROM 2024
  OR e.expected_events IS DISTINCT FROM a.reported_events
  OR e.expected_rank IS DISTINCT FROM a.county_rank;

CREATE TEMP TABLE p3_report_summary AS
SELECT v_snapshot_id AS snapshot_id,
  (SELECT COUNT(DISTINCT event_id) FROM p3_raw_events) AS expected_reported_events,
  (SELECT COALESCE(SUM(reported_events), 0) FROM p3_actual_monthly)
    AS observed_reported_events,
  (SELECT COUNT(*) FROM p3_expected_monthly) AS expected_serving_rows,
  (SELECT COUNT(*) FROM p3_actual_monthly) AS observed_serving_rows,
  (SELECT COUNT(*) FROM p3_monthly_differences) AS monthly_difference_rows,
  (SELECT COUNT(*) FROM (
    SELECT county_fips, hazard, month_number FROM p3_actual_monthly
    GROUP BY county_fips, hazard, month_number HAVING COUNT(*) != 1
  )) AS duplicate_serving_key_groups,
  (SELECT COUNT(*) FROM p3_annual_differences) AS annual_count_or_rank_differences,
  (SELECT COUNT(*) FROM (
    SELECT county_fips, hazard
    FROM `seis-732-david.wf_serving.v_county_hazard_rank`
    WHERE snapshot_id = v_snapshot_id
    GROUP BY county_fips, hazard HAVING COUNT(*) != 1
  )) AS duplicate_annual_key_groups;

-- Result A: the important number, expected/observed rows and diagnostic counts.
SELECT *, observed_reported_events - expected_reported_events AS event_difference,
  IF(expected_reported_events = observed_reported_events
    AND expected_serving_rows = observed_serving_rows
    AND monthly_difference_rows = 0 AND duplicate_serving_key_groups = 0
    AND annual_count_or_rank_differences = 0 AND duplicate_annual_key_groups = 0,
    'PASS', 'FAIL') AS outcome
FROM p3_report_summary;

-- Results B/C: any mismatching groups; empty outputs mean no differences.
SELECT * FROM p3_monthly_differences ORDER BY county_fips, hazard, month_number;
SELECT * FROM p3_annual_differences ORDER BY hazard, county_fips;

ASSERT (SELECT expected_reported_events = observed_reported_events
  AND expected_serving_rows = observed_serving_rows
  AND monthly_difference_rows = 0 AND duplicate_serving_key_groups = 0
  AND annual_count_or_rank_differences = 0 AND duplicate_annual_key_groups = 0
  FROM p3_report_summary)
  AS 'Raw-to-Serving report check failed; inspect the retained diagnostic results.';

-- Result D: executable end-to-end trace and the consequential row-count trap.
-- Raw location repetitions must not become extra reported events in Serving.
SELECT v_snapshot_id AS snapshot_id,
  (SELECT COUNT(*) FROM `seis-732-david.wf_raw.storms_2024_capture`
   WHERE snapshot_id = v_snapshot_id
     AND SAFE_CAST(state_fips_code AS INT64) = 27
     AND UPPER(TRIM(cz_type)) = 'C'
     AND LOWER(TRIM(event_type)) IN
       ('hail', 'thunderstorm wind', 'tornado', 'flash flood')) AS eligible_raw_rows,
  expected_reported_events AS distinct_raw_events,
  (SELECT COUNT(*) FROM `seis-732-david.wf_curated.fact_event_snapshot`
   WHERE snapshot_id = v_snapshot_id) AS curated_event_rows,
  (SELECT SUM(event_count) FROM `seis-732-david.wf_curated.fact_event_snapshot`
   WHERE snapshot_id = v_snapshot_id) AS curated_event_count_sum,
  observed_reported_events AS serving_reported_events
FROM p3_report_summary;
