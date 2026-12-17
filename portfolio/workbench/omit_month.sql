-- DuckDB. Each month is a separate omission scenario for every county.
WITH scenarios AS (
    SELECT snapshot_id, calendar_year, county_fips, county_name, hazard,
           month_number AS omitted_month,
           a.reported_events AS annual_events, a.county_rank AS annual_rank,
           m.reported_events AS omitted_events,
           a.reported_events - m.reported_events AS remaining_events
    FROM annual a JOIN monthly m
    USING (snapshot_id, calendar_year, county_fips, county_name, hazard)
)
SELECT *, CASE WHEN remaining_events > 0 THEN
    RANK() OVER (
        PARTITION BY snapshot_id, calendar_year, hazard, omitted_month
        ORDER BY remaining_events DESC
    )
END AS scenario_rank
FROM scenarios
ORDER BY hazard, omitted_month, remaining_events DESC, county_fips;
