# WeatherForge Analyst Workbench

**How much does June matter?** The published Minnesota warehouse ranks St. Louis County first for flash floods in 2024. This optional Python Shiny application tests what the ranking would look like if the reports for one month were missing. All 48 hazard and month combinations run locally in DuckDB.

![The local Shiny analysis shows 9 remaining flash flood reports when June is omitted.](workbench.png)

## Run locally

Use a complete checkout of the portfolio branch. From the repository root in a Python 3.12 virtual environment, run

```sh
python -m pip install -r portfolio/workbench/requirements.txt
python portfolio/workbench/app.py
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Stop with Ctrl+C. If that port is occupied, add `--port 8010` and use the matching local address. The [standalone atlas](../index.html) remains available without Python.

## Try two cases

| Hazard and omitted month | Full year | Reports left | Change in the lead |
| --- | ---: | ---: | --- |
| Flash flood, June | 76 | 9 | St. Louis goes from 32 to zero. Marshall, Wabasha and Winona tie for first with two each. |
| Thunderstorm wind, August | 363 | 257 | Hennepin drops from 31 to 11. Fillmore and St. Louis tie for first with 14 each. |

Choose the hazard and omitted month, compare any two represented counties and expand **Inspect the DuckDB query**. Download the 80 county results as CSV to check a ranking. Try a month with zero reports to confirm that counts remain unchanged.

The flood example omits **all 67 June flash flood reports statewide**, including the 32 in St. Louis County. This tests dependence on one month. It cannot isolate a single storm episode, establish a reporting error, or estimate losses.

## How the calculation works

[The startup check](../parquet_exports.py) verifies the local Parquet checksums, schemas and values against the [published aggregate](../data/serving.json). DuckDB joins the [annual](../data/county_hazard_rank.parquet) and [monthly](../data/county_hazard_month.parquet) tables by snapshot, year, county and hazard. [The SQL](omit_month.sql) subtracts each month's count from its annual total, then independently ranks all 80 counties within that scenario. Ties share a rank. FIPS orders the display within a tie. Counties with no remaining reports have a blank scenario rank. The published annual rank is preserved, including for zero totals.

The [atlas](../README.md) serves a fixed snapshot to readers. Shiny adds a local what-if calculation and a downloadable table for analysts. Both use the same export. The original [WeatherForge](https://github.com/DavidBraun777/WeatherForge) Shiny dashboard explores historical and weather context over a longer time range.

## Boundaries and checks

Dependency installation requires network access. The running workbench binds to `127.0.0.1`, checks host and browser origin, accepts no SQL or file paths from the browser, and closes DuckDB before serving the UI. It uses no Google credentials. Keep it on a trusted local computer. There is no multiuser authentication. Restart after a verified export refresh.

To run the independent calculations and browser test, use the same environment and run

```sh
python -m pip install playwright==1.62.0
python -m playwright install chromium
python portfolio/workbench/smoke_workbench.py
```

The test compares all 3,840 county scenarios against a direct sum of the other eleven months, checks HTTP rejection for foreign hosts and origins, verifies two simulated rankings and a CSV download, and checks layout at four widths. It starts and stops a temporary loopback server.
