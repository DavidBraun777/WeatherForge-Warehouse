-- Read-only GoogleSQL, US. Set maximum bytes billed to 1073741824.
-- Export as JSON. Only county-level aggregates leave BigQuery.
WITH published AS (
  SELECT snapshot_id
  FROM `seis-732-david.wf_curated.dim_snapshot`
  WHERE snapshot_id = 'p2_20261201_01' AND publication_status = 'published'
    AND source_table = 'bigquery-public-data.noaa_historic_severe_storms.storms_2024'
    AND scope_version = 'mn_2024_county_four_hazards_v1'
    AND transform_version = 'wf_event_v1'
    AND raw_row_count = 85896 AND curated_event_count = 809
), monthly AS (
  SELECT m.*
  FROM `seis-732-david.wf_serving.v_county_hazard_month` AS m
  JOIN published USING (snapshot_id)
), annual AS (
  SELECT a.*
  FROM `seis-732-david.wf_serving.v_county_hazard_rank` AS a
  JOIN published USING (snapshot_id)
), independent AS (
  SELECT snapshot_id,
         EXTRACT(YEAR FROM event_begin_time) AS calendar_year,
         FORMAT('%02d%03d', SAFE_CAST(state_fips_code AS INT64),
                SAFE_CAST(cz_fips_code AS INT64)) AS county_fips,
         LOWER(TRIM(event_type)) AS hazard,
         EXTRACT(MONTH FROM event_begin_time) AS month_number,
         COUNT(DISTINCT NULLIF(TRIM(event_id), '')) AS raw_events
  FROM `seis-732-david.wf_raw.storms_2024_capture`
  JOIN published USING (snapshot_id)
  WHERE SAFE_CAST(state_fips_code AS INT64) = 27
    AND UPPER(TRIM(cz_type)) = 'C'
    AND LOWER(TRIM(event_type)) IN ('hail', 'thunderstorm wind', 'tornado', 'flash flood')
  GROUP BY 1, 2, 3, 4, 5
)
-- Preserve unmatched groups for rejection by the importer. Only an absent
-- Raw group can mean zero. A missing Serving cell must stay NULL.
SELECT snapshot_id, calendar_year, county_fips, county_name, hazard, month_number,
       m.reported_events AS month_events, a.reported_events AS annual_events,
       a.county_rank, COALESCE(i.raw_events, 0) AS raw_events
FROM monthly AS m
FULL OUTER JOIN annual AS a
  USING (snapshot_id, calendar_year, county_fips, county_name, hazard)
FULL OUTER JOIN independent AS i
  USING (snapshot_id, calendar_year, county_fips, hazard, month_number)
ORDER BY hazard, county_rank, county_fips, month_number;
