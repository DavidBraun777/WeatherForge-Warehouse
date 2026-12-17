# Export the complete 2024 Serving grid

The atlas uses the [verified aggregate](data/serving.json) from the December 1 capture, published December 2, 2026. The [P4 report](../product/README.md) retains the original 24 leading county and hazard pairs. This branch adds all 320 pairs and their monthly counts.

## December 17, 2026 verification

Two read-only GoogleSQL jobs ran in the US region in project `seis-732-david` with temporary results, session mode off and a 1 GiB cap per query. These are the measurements displayed in BigQuery Studio. Job IDs stay in the project history.

| Job | Finished (Central) | Processed | Billed | Output |
| --- | --- | ---: | ---: | --- |
| [SQL 13](../sql/13_export_serving.sql) | 4:01:44 PM | 4.79 MB | 60 MB | 3,840 county, hazard and month rows |
| Same SQL with the transfer wrapper below | 4:03:28 PM | 4.79 MB | 60 MB | 320 groups of 12 months |

Studio truncated its JSON display for the first job. The second job placed the same SQL inside a common table expression and retained the month, Serving count and independent Raw count in every tuple. The complete JSON array passed [the importer](serving.py). Expanding it produced the same saved file byte for byte as importing the 3,840 unpacked rows. For a normal export, use SQL 13 directly.

- All 3,840 Raw and Serving count comparisons matched. Of these groups, 309 recorded events and 3,531 had zero reports.
- The 809 distinct events comprise 363 thunderstorm wind, 336 hail, 76 flash flood and 34 tornado reports. All 32 St. Louis County flash floods started in June.
- The [independent NOAA aggregate](data/noaa.json) agrees on every Minnesota monthly count and all 320 annual totals and ranks. The comparison cannot verify national or individual event identity.
- The canonical row SHA-256 is `dd087fbea4912c16e398c19f064634cc5ffefb4e9769bed0ceeb11ac52151494`. [build.py](build.py) checks the independent reference and refuses a missing or inconsistent export.

<details>
<summary>Reproduce the compact transfer in BigQuery Studio</summary>

Replace the comment inside `cells` with [SQL 13](../sql/13_export_serving.sql), omitting its final semicolon. Save the grouped rows as one JSON array. Import that file with the same `--input` option used below. Each `monthly` string contains January through December in order. The importer checks group size, month sequence and both counts before writing.

```sql
WITH cells AS (
  -- Insert SQL 13 here.
)
SELECT snapshot_id, calendar_year, county_fips, county_name, hazard,
       annual_events, county_rank,
       STRING_AGG(FORMAT('%d:%d:%d', month_number, month_events, raw_events),
                  ',' ORDER BY month_number) AS monthly,
       COUNT(*) AS group_size
FROM cells
GROUP BY snapshot_id, calendar_year, county_fips, county_name, hazard,
         annual_events, county_rank
ORDER BY hazard, county_rank, county_fips;
```

</details>

## Retrieve and verify

Run commands from the repository root. [SQL 13](../sql/13_export_serving.sql) is one read-only US query. It needs a BigQuery job in `seis-732-david` and read access to the retained Raw capture, snapshot registry and Serving views. It exports aggregate counts only. Public dashboard readers need no warehouse access.

With an authenticated Google Cloud `bq` CLI and Python 3.12, run

```sh
python portfolio/serving.py --bq
python portfolio/serving.py --check
```

The CLI sets a 1 GiB maximum bytes billed and requests up to 3,841 rows to detect overflow. Alternatively, run SQL 13 in BigQuery Studio with the same limit of 1,073,741,824 bytes. Download the full result in JSON, newline-delimited JSON or CSV and import it locally.

```sh
python portfolio/serving.py --input /path/to/serving-export.json
python portfolio/serving.py --check
```

Keep the original download and job identifier outside the public site. The importer uses the Python standard library and stages a replacement for `portfolio/data/serving.json` only after all checks pass. If the query or validation fails, the previous file stays in place. The exporter does not publish the site, change IAM or write to BigQuery.

## What gets checked

- The published 2024 edition has 80 represented Minnesota counties × 4 hazards × 12 start months. Every one of the 3,840 cells must occur exactly once. An empty or truncated result fails.
- The SQL counts distinct eligible event IDs independently in retained Raw. Each monthly Serving count must match that aggregate. A missing monthly or annual Serving value fails import, even when the Raw count is zero.
- For all 320 county and hazard pairs, monthly counts must sum to the exported annual total. Competition ranks must agree with the counts, including ties. The 809 events span six active months. Label and FIPS pairs must match the [county geography](GEOGRAPHY.md).
- The 24 leading pairs must match the [saved P3 shortlist](../evidence/p3_20261202_01/run-summary.json). St. Louis County must have 32 June flash floods, consistent with the frozen replay.
- The compact file stores the snapshot ID, year, SHA-256 checksums and 320 annual records. Each record contains county FIPS, county name, hazard, 12 counts in January–December order, annual count and rank. An explicit monthly zero means no eligible event reported in that group. The other seven counties have no row in this capture.
- Offline verification checks the file structure, reference totals, ranks and checksums for accidental edits. The checksums do not authenticate a cloud job. Keep the BigQuery job record to establish the source.

To run the importer tests and the local DuckDB translation of SQL 13, install the existing test dependencies. The tests use temporary synthetic data only.

```sh
python -m pip install -r tests/requirements.txt
python -m unittest discover -s portfolio -p 'test_serving.py' -v
```
