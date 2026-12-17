# Query the WeatherForge snapshot offline

The original [WeatherForge data lake](https://github.com/DavidBraun777/WeatherForge/blob/935018f4c8c96c362072b0f8f8cb339cb60b3aaf/data_dictionary.md) stores event records and station observations in Parquet. Here the same format carries two **aggregate** tables from the [BigQuery export](SERVING.md). Use the lake to investigate individual reports and the warehouse to compare published counts consistently across counties.

| Download | One row represents | Rows | Zstandard bytes |
| --- | --- | ---: | ---: |
| [county_hazard_month.parquet](data/county_hazard_month.parquet) | Snapshot, year, county, hazard and start month | 3,840 | 3,441 |
| [county_hazard_rank.parquet](data/county_hazard_rank.parquet) | Snapshot, year, county and hazard | 320 | 3,568 |

[Snapshot manifest](data/snapshot_manifest.json) · [Source aggregate](data/serving.json) · [Export code](parquet_exports.py) · [Tests](test_parquet_exports.py)

The files total 7,009 bytes before the manifest. The compact JSON is 45,542 bytes, or 2,913 bytes with gzip level 9. Parquet gives an analyst typed columns and direct SQL access. The single-file dashboard embeds the JSON so it opens without a Parquet reader. These sizes describe local files, independent of browser transfer compression.

## Inspect the June result

From the repository root, use a DuckDB SQL client or the Python package in [tests/requirements.txt](../tests/requirements.txt). Both files work locally without a Google account. Keep the five-character county FIPS as text.

```sql
SELECT m.county_name, m.reported_events AS june_reports,
       a.reported_events AS annual_reports, a.county_rank
FROM read_parquet('portfolio/data/county_hazard_month.parquet') AS m
JOIN read_parquet('portfolio/data/county_hazard_rank.parquet') AS a
  USING (snapshot_id, calendar_year, county_fips, hazard)
WHERE m.snapshot_id = 'p2_20261201_01' AND m.calendar_year = 2024
  AND m.hazard = 'flash flood' AND m.month_number = 6
  AND m.county_fips = '27137';
```

St. Louis County ranks first with 32 June reports and 32 for the year. Annual ranks apply within the selected hazard and retain ties. Summing an annual measure after joining every month repeats each annual total twelve times. When comparing captures, keep each snapshot separate.

The monthly table includes 3,531 zeroes. Each indicates no qualifying report in that group. The seven counties outside the 80 represented by the capture have no records in these tables. Event counts alone cannot distinguish individual weather systems.

## Rebuild and verify

With Python 3.12, run these commands from the repository root. To validate the checked-in edition without rewriting it, omit the generation command on the second line.

```sh
python -m pip install -r tests/requirements.txt
python portfolio/parquet_exports.py
python portfolio/parquet_exports.py --check
python -m unittest discover -s portfolio -p 'test_parquet_exports.py' -v
```

Generation validates [serving.json](data/serving.json), stages both files, reopens them, checks every field against a separate Python expansion and replaces the manifest last. Verification checks both SHA-256 digests before opening the tables, then checks types, compression and row values. A missing or changed file stops the check. The manifest also records the export SQL and canonical row digests. These checks detect drift. Use a trusted repository revision for provenance because data and checksums can be edited together.
