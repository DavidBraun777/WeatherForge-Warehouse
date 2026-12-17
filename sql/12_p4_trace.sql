-- Optional read-only GoogleSQL for a reviewer with warehouse access.
-- Project seis-732-david, US. Set maximum bytes billed to 1073741824.
-- Pin the report's published capture even if another has since been published.
WITH target AS (
  SELECT snapshot_id, 2024 AS calendar_year, 6 AS month_number,
         '27137' AS county_fips, 'flash flood' AS hazard
  FROM `seis-732-david.wf_curated.dim_snapshot`
  WHERE snapshot_id = 'p2_20261201_01' AND publication_status = 'published'
), raw_counts AS (
  SELECT COUNT(*) AS source_rows,
         COUNT(DISTINCT NULLIF(TRIM(r.event_id), '')) AS raw_events
  FROM `seis-732-david.wf_raw.storms_2024_capture` AS r
  JOIN target AS t USING (snapshot_id)
  WHERE UPPER(TRIM(r.cz_type)) = 'C'
    AND FORMAT('%02d%03d', SAFE_CAST(r.state_fips_code AS INT64),
               SAFE_CAST(r.cz_fips_code AS INT64)) = t.county_fips
    AND LOWER(TRIM(r.event_type)) = t.hazard
    AND EXTRACT(YEAR FROM r.event_begin_time) = t.calendar_year
    AND EXTRACT(MONTH FROM r.event_begin_time) = t.month_number
), fact_counts AS (
  SELECT COALESCE(SUM(f.event_count), 0) AS curated_events
  FROM `seis-732-david.wf_curated.fact_event_snapshot` AS f
  JOIN `seis-732-david.wf_curated.dim_county` AS c USING (county_key)
  JOIN `seis-732-david.wf_curated.dim_hazard` AS h USING (hazard_key)
  JOIN `seis-732-david.wf_curated.dim_date` AS d USING (date_key)
  JOIN target AS t ON f.snapshot_id = t.snapshot_id AND c.county_fips = t.county_fips
    AND h.hazard = t.hazard AND d.calendar_year = t.calendar_year
    AND d.month_number = t.month_number
)
-- The annual view ranks all counties before the join selects St. Louis.
-- A missing Serving match stays NULL so it cannot look like a zero count.
SELECT t.snapshot_id, t.calendar_year, t.month_number, t.county_fips, t.hazard,
       r.source_rows, r.raw_events, f.curated_events, m.reported_events AS serving_events,
       a.reported_events AS annual_events, a.county_rank
FROM target AS t
CROSS JOIN raw_counts AS r
CROSS JOIN fact_counts AS f
LEFT JOIN `seis-732-david.wf_serving.v_county_hazard_month` AS m
  USING (snapshot_id, calendar_year, county_fips, hazard, month_number)
LEFT JOIN `seis-732-david.wf_serving.v_county_hazard_rank` AS a
  USING (snapshot_id, calendar_year, county_fips, hazard);
