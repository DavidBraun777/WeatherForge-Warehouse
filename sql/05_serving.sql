-- P3 / GoogleSQL: expose the accepted Curated event measure to an analyst.
-- Run after 04_acceptance.sql, in seis-732-david / US, session mode OFF.
-- Set Maximum bytes billed = 1073741824 in the client/UI.
-- Creating these views does not publish a capture. Run 06_serving_check.sql
-- and pass the publication gate before using the current-report views.
-- Explicit-capture views include compatible curated_ready candidates so they
-- can be checked BEFORE publication. Select exactly one snapshot_id.

DECLARE v_snapshot_id STRING DEFAULT 'p2_20261201_01';

CREATE SCHEMA IF NOT EXISTS `seis-732-david.wf_serving`
OPTIONS(location = 'US');

-- Grain: one capture / source-represented county / hazard / 2024 month.
-- reported_events = SUM(Curated event_count), with zero for an empty group.
-- A zero means no recorded eligible event in this capture; it does not prove
-- complete observation. The represented counties are NOT a statewide census.
CREATE OR REPLACE VIEW `seis-732-david.wf_serving.v_county_hazard_month` AS
WITH captures AS (
  SELECT snapshot_id
  FROM `seis-732-david.wf_curated.dim_snapshot`
  WHERE publication_status IN ('curated_ready', 'published')
    AND source_table = 'bigquery-public-data.noaa_historic_severe_storms.storms_2024'
    AND scope_version = 'mn_2024_county_four_hazards_v1'
    AND transform_version = 'wf_event_v1'
), represented_counties AS (
  SELECT DISTINCT f.snapshot_id, c.county_fips, c.county_name
  FROM `seis-732-david.wf_curated.fact_event_snapshot` AS f
  JOIN captures AS s USING (snapshot_id)
  JOIN `seis-732-david.wf_curated.dim_county` AS c USING (county_key)
), calendar_months AS (
  SELECT DISTINCT calendar_year, month_number
  FROM `seis-732-david.wf_curated.dim_date`
  WHERE calendar_year = 2024
), event_totals AS (
  SELECT f.snapshot_id, c.county_fips, h.hazard, d.month_number,
         SUM(f.event_count) AS reported_events
  FROM `seis-732-david.wf_curated.fact_event_snapshot` AS f
  JOIN captures AS s USING (snapshot_id)
  JOIN `seis-732-david.wf_curated.dim_county` AS c USING (county_key)
  JOIN `seis-732-david.wf_curated.dim_hazard` AS h USING (hazard_key)
  JOIN `seis-732-david.wf_curated.dim_date` AS d USING (date_key)
  WHERE d.calendar_year = 2024
  GROUP BY f.snapshot_id, c.county_fips, h.hazard, d.month_number
)
SELECT s.snapshot_id, m.calendar_year, c.county_fips, c.county_name,
       h.hazard, m.month_number, COALESCE(t.reported_events, 0) AS reported_events
FROM captures AS s
JOIN represented_counties AS c USING (snapshot_id)
CROSS JOIN `seis-732-david.wf_curated.dim_hazard` AS h
CROSS JOIN calendar_months AS m
LEFT JOIN event_totals AS t
  ON t.snapshot_id = s.snapshot_id AND t.county_fips = c.county_fips
  AND t.hazard = h.hazard AND t.month_number = m.month_number
WHERE h.hazard IN ('hail', 'thunderstorm wind', 'tornado', 'flash flood');

-- Select ONE latest published compatible capture, never latest per event.
-- snapshot_id breaks a captured_at tie deterministically.
CREATE OR REPLACE VIEW `seis-732-david.wf_serving.v_current_county_hazard_month` AS
SELECT m.*
FROM `seis-732-david.wf_serving.v_county_hazard_month` AS m
WHERE m.snapshot_id = (
  SELECT snapshot_id
  FROM `seis-732-david.wf_curated.dim_snapshot`
  WHERE publication_status = 'published'
    AND source_table = 'bigquery-public-data.noaa_historic_severe_storms.storms_2024'
    AND scope_version = 'mn_2024_county_four_hazards_v1'
    AND transform_version = 'wf_event_v1'
  ORDER BY captured_at DESC, snapshot_id DESC
  LIMIT 1
);

-- Direct answer to the primary question. Grain: capture / county / hazard / year.
-- Equal event totals receive equal rank. Order the displayed result separately
-- by county_rank, county_fips; putting county_fips in RANK would break ties.
CREATE OR REPLACE VIEW `seis-732-david.wf_serving.v_county_hazard_rank` AS
WITH annual AS (
  SELECT snapshot_id, calendar_year, county_fips, county_name, hazard,
         SUM(reported_events) AS reported_events
  FROM `seis-732-david.wf_serving.v_county_hazard_month`
  GROUP BY snapshot_id, calendar_year, county_fips, county_name, hazard
)
SELECT *, RANK() OVER (
  PARTITION BY snapshot_id, calendar_year, hazard ORDER BY reported_events DESC
) AS county_rank
FROM annual;

CREATE OR REPLACE VIEW `seis-732-david.wf_serving.v_current_county_hazard_rank` AS
SELECT r.*
FROM `seis-732-david.wf_serving.v_county_hazard_rank` AS r
WHERE r.snapshot_id IN (
  SELECT DISTINCT snapshot_id
  FROM `seis-732-david.wf_serving.v_current_county_hazard_month`
);

-- Compact candidate preview. Save actual results; this is not the quality gate.
SELECT snapshot_id, county_fips, county_name, hazard, reported_events, county_rank
FROM `seis-732-david.wf_serving.v_county_hazard_rank`
WHERE snapshot_id = v_snapshot_id AND county_rank <= 5
ORDER BY hazard, county_rank, county_fips;
