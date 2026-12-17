# Export the complete 2024 Serving grid

The public P4 report contains 24 county and hazard pairs and a single monthly example from a replay. Its totals alone cannot recover the other data. To prepare the complete edition, retrieve the retained, published BigQuery snapshot `p2_20261201_01`. Do not backfill missing counties with zeroes or substitute the current NOAA table.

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
