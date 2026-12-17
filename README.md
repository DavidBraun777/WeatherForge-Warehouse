# WeatherForge Warehouse

**32 flash flood reports. One NOAA episode.** St. Louis County ranked first in Minnesota for 2024 flash flood events. Counting distinct NOAA episodes moves it into a tie for fourth. Which county would you choose for a preparedness exercise?

[**Download the interactive atlas**](https://github.com/DavidBraun777/WeatherForge-Warehouse/raw/refs/heads/portfolio/warehouse-explorer/portfolio/index.html) · [Two-project case study](portfolio/PLATFORM.md) · [Analyst workbench](portfolio/workbench/README.md) · [Original WeatherForge](https://github.com/DavidBraun777/WeatherForge) · [David Braun](https://www.dbraun.io/)

[![WeatherForge investigation with a map of reported event starts, a report near Chisholm and a half-hour histogram](portfolio/preview.png)](portfolio/README.md)

Open the downloaded HTML file in your browser. If GitHub shows code, choose **Download raw file** on the [file page](portfolio/index.html). All five views and the data downloads work offline. The satellite illustrates the theme. The report locations come from NOAA Storm Events.

## Try the investigation

1. In **Investigation**, play the 32 reports in order. The first starts at 13:32 near Chisholm. The last starts at 20:02 on the same day, June 18, 2024. Both times use NOAA’s recorded `CST-6` clock. Select **Episodes** to see why Marshall, Polk and Winona rise to the top. [How the episode was identified](portfolio/EPISODE.md)
2. In **County map**, compare St. Louis and Itasca, then select June. Start monthly playback or download the annual and monthly Parquet tables. Hatching distinguishes seven counties outside coverage from measured zeroes. [Map preview](portfolio/atlas.png)
3. In **Lineage**, follow 885 eligible location rows to 809 distinct events. In **Replay**, watch a controlled change reduce the June count from 32 to 31 while the county holds first place. [Recorded comparisons](evidence/p3_20261202_01/run-summary.json)
4. In **Systems**, choose a scenario to compare the lake and warehouse. In the separate **Shiny workbench**, omit June and see why just nine of 76 statewide flash flood reports remain. [Run locally](portfolio/workbench/README.md)

## How the projects fit together

The [original team project](https://github.com/DavidBraun777/WeatherForge/tree/935018f4c8c96c362072b0f8f8cb339cb60b3aaf) used Python and Parquet to explore 55,384 Minnesota event records across 1950–2025. This warehouse preserves a specific 2024 capture in BigQuery and publishes county rankings that can be checked and reproduced. The warehouse ingests its source independently. The lake provides event detail and a second way to test the result.

```mermaid
flowchart TB
    NOAA["NOAA Storm Events"] --> Lake["Minnesota lake · Parquet"]
    NOAA --> Raw["BigQuery Raw · 85,896 rows"]
    Lake --> Historic["Historical Shiny dashboard"]
    Lake -->|2024 events| Join["Match 809 event keys"]
    Detail["NOAA detail with episode IDs"] --> Join
    Raw --> Facts["Curated · 809 event facts"]
    Facts --> Serving["Serving · 3,840 counts and 320 ranks"]
    Join --> Check["Compare counts and ranks"]
    Serving --> Check
    Check --> Atlas["Offline atlas and 32-report investigation"]
    Serving --> Files["Verified Parquet tables"]
    Files --> Local["Local Shiny workbench"]
    classDef lake fill:#e5efff,stroke:#3264a1,color:#102f3a
    classDef warehouse fill:#dcf2e9,stroke:#08736e,color:#102f3a
    classDef checks fill:#fff0dc,stroke:#b35e20,color:#532b13
    class Lake,Historic lake
    class Raw,Facts,Serving,Files,Local warehouse
    class Join,Check,Atlas checks
```

**Where the evidence meets.** The lake and NOAA detail files match on 809 event IDs with the same county, hazard and month. Their aggregates agree with all 3,840 warehouse monthly counts and 320 annual totals and ranks. The published warehouse export contains no episode identifiers. A [separate source comparison](portfolio/episode.py) supports the episode finding.

| When the task is to… | Use | Tradeoff |
| --- | --- | --- |
| Explore historical patterns and narratives | [WeatherForge data lake](https://github.com/DavidBraun777/WeatherForge/blob/935018f4c8c96c362072b0f8f8cb339cb60b3aaf/data_dictionary.md) | Broad coverage and flexible local analysis. Reporting practices vary across decades. |
| Defend a published number | [Warehouse](docs/p2-build.md) | Fixed definitions, traceable inputs and replay tests. Extending the model takes additional work. |
| Explain an outlier | [Both systems](portfolio/PLATFORM.md) | A richer explanation depends on verified joins and matching scope. |
| Share results without cloud access | [Offline atlas](portfolio/README.md) or [local Shiny](portfolio/workbench/README.md) | A small public snapshot limits query exposure. New observations need a controlled refresh. |

## Run and verify

Use the [atlas guide](portfolio/README.md) for the full test suite. To try all 48 missing-month scenarios, use Python 3.12 in a virtual environment at the root of this branch.

```sh
python -m pip install -r portfolio/workbench/requirements.txt
python portfolio/workbench/app.py
```

Open [the workbench on localhost](http://127.0.0.1:8000/). The app reads the [monthly](portfolio/data/county_hazard_month.parquet) and [annual](portfolio/data/county_hazard_rank.parquet) tables after verifying their [manifest](portfolio/data/snapshot_manifest.json).

**Security and freshness.** The maintainer exported published snapshot `p2_20261201_01` on December 17, 2026. Only a deliberate [private refresh](portfolio/SERVING.md) requires BigQuery. Readers and validation jobs need no Google credentials. The [read-only workflow](.github/workflows/portfolio-validation.yml) checks data, browser behavior and the [release boundary](portfolio/SECURITY.md). It cannot deploy the site.

## Original course delivery

The portfolio edition is isolated on `portfolio/warehouse-explorer`. The [P4 dashboard](https://davidbraun777.github.io/WeatherForge-Warehouse/), [grading commit](https://github.com/DavidBraun777/WeatherForge-Warehouse/commit/a02c5c56c8fc7031b5d2d9d529c6bf149235de57), [PDF](product/report/WeatherForge_Historical_Report.pdf) and [submission guide](product/README.md) describe the original shortlist. The [archived README](https://github.com/DavidBraun777/WeatherForge-Warehouse/blob/a02c5c56c8fc7031b5d2d9d529c6bf149235de57/README.md) retains the milestone history and complete file index.

[Dimensional model](docs/model.svg) · [Acceptance SQL](sql/04_acceptance.sql) · [Serving SQL](sql/05_serving.sql) · [Independent Raw check](sql/06_serving_check.sql) · [Export SQL](sql/13_export_serving.sql) · [Parquet schema](portfolio/PARQUET.md)

**Credits.** David Braun developed this warehouse for SEIS 732. The earlier SEIS 745 project was a collaboration with Odin Lee and Jannah ElNemr. [WeatherForge on dbraun.io](https://www.dbraun.io/case-studies/weatherforge) covers that work. NOAA/NCEI supplied the underlying reports. [Map credits](portfolio/GEOGRAPHY.md) and [AI assistance and verification](portfolio/README.md#validation-and-publication) document sources and checks.
