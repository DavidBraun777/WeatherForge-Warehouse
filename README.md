# WeatherForge Warehouse

## Minnesota storm atlas

**What would a county ranking miss?** St. Louis County had 32 reported flash floods in 2024. All 32 started in June. In a controlled test, removing one report from the Minnesota results left the county in first place. The atlas lets you explore the monthly pattern and replay the change.

[**Download the interactive preview**](https://github.com/DavidBraun777/WeatherForge-Warehouse/raw/refs/heads/portfolio/warehouse-explorer/portfolio/index.html) · [Source and validation guide](portfolio/README.md) · [BigQuery export](sql/13_export_serving.sql)

Open the downloaded HTML file locally. The map and downloads use a [December 17 export](portfolio/data/serving.json) from the published BigQuery snapshot. All **3,840 monthly counts** and **320 annual totals and ranks** agree with a separate NOAA extract. [See the checks](portfolio/SERVING.md). This branch leaves the [submitted P4 site](https://davidbraun777.github.io/WeatherForge-Warehouse/) and [grading commit](https://github.com/DavidBraun777/WeatherForge-Warehouse/commit/a02c5c56c8fc7031b5d2d9d529c6bf149235de57) intact.

[![Minnesota county map of 2024 flash flood reports with St. Louis County selected, a monthly chart and tied county rankings](portfolio/preview.png)](portfolio/README.md)

## Submitted P4 product

**Minnesota storm reports, 2024** · David Braun · SEIS 732 · P4

[**Open the interactive dashboard**](https://davidbraun777.github.io/WeatherForge-Warehouse/) · [Two-page report (PDF)](product/report/WeatherForge_Historical_Report.pdf) · [Rankings (CSV)](product/report/leading_counties.csv) · [Product guide and verification](product/README.md)

Which county should a Minnesota insurance analyst investigate first for a severe-weather preparedness exercise? Select a hazard and compare **distinct reported events** across the 80 counties represented in this BigQuery capture.

| Hazard | Leading county | Leader events | Runner-up | Runner-up events |
| --- | --- | ---: | --- | ---: |
| Flash flood | St. Louis | 32 | Itasca | 5 |
| Hail | St. Louis | 39 | Itasca | 26 |
| Thunderstorm wind | Hennepin | 31 | Fillmore and St. Louis | 15 each |
| Tornado | Aitkin | 3 | Seven counties tied | 2 each |

**Start a flash flood review in St. Louis County in June 2024.** The published annual ranking shows 32 events. A [replay of the frozen input](evidence/p3_20261202_01/run-summary.json) places all 32 in June. Check which reports share a storm system before selecting an exercise scenario. These counts alone cannot estimate insured losses.

The report retains ties through fifth place. A five-row cap per hazard would omit **four equally ranked entries**. [See the comparison](product/README.md#why-the-shortlist-has-24-rows) or select **Highlight rows a five-county limit would drop** on the dashboard.

**Access and dates.** The dashboard and PDF are public. Neither requires a login, installation or access to BigQuery. If GitHub's preview is unavailable, use **Download raw file**. The warehouse captured the source on **December 1, 2026** and published the validated results on **December 2**. This fixed report uses one capture, `p2_20261201_01`. Opening it never refreshes the data.

[Trace the 32 events](product/README.md#trace-the-32-flash-floods) · [Rebuild and refresh](product/README.md#reproduce-this-edition) · [AI assistance and verification](product/README.md#accountability)

## Warehouse evidence

The [P2–P3 build note](docs/p2-build.md) documents the BigQuery runs. Of **85,896 annual Raw rows**, **885** met the Minnesota, county and hazard filters. They produced **809 event facts**, **3,840 monthly rows** and **320 annual county and hazard rows**. Both acceptance checks and the independent Serving check passed.

The same-input replay and restoration matched every Serving row and value. One isolated test update changed the St. Louis June flash flood count **32 → 31 → 32** and the statewide event total **809 → 808 → 809**. The nine-field Raw input was fully restored. The [results](evidence/p3_20261202_01/run-summary.json) and [job metadata](evidence/p3_20261202_01/job-metadata.json) retain the observations.

<details>
<summary>Earlier milestones and design decisions</summary>

The initial combined reliability job hit the billing cap before the controlled update. Splitting build, validation, and recording into separate jobs completed the work under the same **1 GiB per-job cap**; the build note records the failure and recovery.

The [P1 plan](docs/p1-plan.md) defines the event grain, dimensional model, and history behavior. Chandler's November 10 feedback confirms P0 approval and rates the shown P1 criteria **C1 Advanced** and **C2 Proficient**. He recommends one complete capture with reconciled event counts and a clearer account of which pieces work.

| Component | Current evidence |
| --- | --- |
| P0 source feasibility | Executed October 21, 2026; dated results retained below. |
| P1 model and history plan | Assessed by Chandler; feedback recorded in the plan. |
| P2 Raw and Curated | Executed December 1, 2026 in `seis-732-david` / `US`: 85,896 annual Raw rows; 885 eligible source rows; 809 event facts; capture `p2_20261201_01` was `curated_ready` at the P2 close. |
| P2 acceptance | C1 Curated grain/relationships and C2 independent Raw-to-Curated reconciliation both PASS with zero violations. All 17 diagnostic metrics are zero; grouped differences are empty. |
| P3 Serving | `05_serving.sql` completed December 2; four views provide snapshot-specific and current monthly counts/annual ranks. Current views expose published captures only. |
| P3 independent report check | **PASS**; [report result](evidence/p3_20261202_01/report-check.json) and [Raw-to-Serving trace](evidence/p3_20261202_01/lineage-trace.json) retained. |
| P3 reliability and publication | **PASS**: full same-input/restored equality, one-row change traced, exact Raw restoration; production capture is `published` with 809 events. |
| P3 Part 4 / C2 | N/A: P1's recorded C2 rating is Proficient. |

**Primary question:** Which Minnesota counties had the most distinct reported events for a selected hazard in 2024?

**Supporting question:** How were those events distributed across the months of 2024?

The scope is **2024**, Minnesota state FIPS **27**, county-coded records (`cz_type = 'C'`), and **hail, thunderstorm wind, tornado, and flash flood**. The design supports comparison across complete captures. This edition contains one published capture.

The model preserves one fact per reported event per successful capture. Repeated source locations do not become additional events. A report selects one published capture; a comparison aggregates two captures separately. Version history begins with source states the warehouse actually retains.

</details>

## Project files

| File | Purpose |
| --- | --- |
| [Product guide](product/README.md) | Reader instructions, definitions, refresh procedure and verification results |
| [Report builder](product/build_report.py) | Create and check the PDF, HTML, CSV and JSON from saved BigQuery results |
| [sql/12_p4_trace.sql](sql/12_p4_trace.sql) / [tests](tests/test_p4_trace.py) | Optional read-only check of the June result against one published capture |
| [docs/p2-build.md](docs/p2-build.md) | Single P2–P3 build note: definitions, run order, observed results, predictions, lineage, and remaining evidence |
| [sql/02_ingest.sql](sql/02_ingest.sql) | Preserve one full annual nine-field Raw capture and its registry record |
| [sql/03_curate.sql](sql/03_curate.sql) | Validate captured input and build event facts with dimensions |
| [sql/04_acceptance.sql](sql/04_acceptance.sql) | Check Curated grain/joins and independently reconcile Raw events to Curated counts |
| [sql/05_serving.sql](sql/05_serving.sql) | Create monthly counts and annual county rankings, including current-published views |
| [sql/06_serving_check.sql](sql/06_serving_check.sql) | Independently reconcile retained Raw to Serving totals, groups, and ranks |
| [sql/07_prepare_reliability.sql](sql/07_prepare_reliability.sql) | Freeze the retained input and install isolated replay procedures |
| [sql/08_reliability/](sql/08_reliability) | Separate build, validation, and record jobs for baseline, full rerun, numeric update, and restoration |
| [sql/09_restore_test.sql](sql/09_restore_test.sql) | Emergency restoration if the reliability run stops after its test update |
| [sql/10_publish.sql](sql/10_publish.sql) | Recheck acceptance and Serving before publishing the completed capture |
| [sql/11_evidence.sql](sql/11_evidence.sql) | Export final compact observations without raw source extracts |
| [P3 final results](evidence/p3_20261202_01/run-summary.json) / [execution log](evidence/p3_20261202_01/execution-log.json) | Published report, phase traces, exact comparisons, and script-to-job map |
| [Job metadata](evidence/p3_20261202_01/job-metadata.json) / [metadata query](evidence/p3_20261202_01/job-metadata.sql) | Times, processed/billed bytes, errors, and query hashes |
| [scripts/build_p3_reliability.py](scripts/build_p3_reliability.py) | Generate 07–10 from the pipeline SQL and record source hashes |
| [P2 tests](tests/test_p2_sql_logic.py) / [P3 tests](tests/test_p3_serving_sql.py) | Local synthetic checks; these do not replace BigQuery execution |
| [docs/p1-plan.md](docs/p1-plan.md) | P1 model/history decisions, observed grain evidence, and November 10 feedback memo |
| [docs/model.svg](docs/model.svg) | Event snapshot fact, dimensions, keys, measures, and relationships |
| [sql/01_source_profile.sql](sql/01_source_profile.sql) | Focused reproduction of the P0 grain check and additional unexecuted diagnostics |
| [docs/p0-feasibility.md](docs/p0-feasibility.md) | P0 proposal and need-to-source fit |
| [sql/00_feasibility.sql](sql/00_feasibility.sql) | Original read-only Q1–Q3 feasibility checks |
| [evidence/p0-feasibility-results.md](evidence/p0-feasibility-results.md) | Recorded BigQuery metadata, results, query jobs, and costs |

## P3 execution and local verification

The documented retained-capture path is **04 → 05 → 06 → 07 → reliability phases → 10 → 11** in project `seis-732-david`, location `US`, with session mode OFF and a **1,073,741,824-byte maximum per job**. In [sql/08_reliability/](sql/08_reliability), run **build → [validate.sql](sql/08_reliability/validate.sql) → record** for each phase; the [build note](docs/p2-build.md#frozen-input-and-reproducible-replay) links the exact order and records the billing-limit recovery.

The completed replay used frozen input in isolated `wf_p3_test_*` datasets and ID `p3_replay_20261202_01`. Preserve saved baseline and phase evidence; these first-run scripts must not be blindly rerun over completed state. The build note records the actual recovery entry point and fresh-run order. Script 09 is emergency restoration only and was not needed.

**P3 local verification:** all 13 generated SQL/manifest files reproduced byte-for-byte and all 15 synthetic tests passed; [saved output](evidence/p3_20261202_01/local-validation.txt). These local checks remain separate from the observed BigQuery evidence.

When pipeline SQL changes, regenerate the replay scripts with `python scripts/build_p3_reliability.py`. Install [tests/requirements.txt](tests/requirements.txt), then run `python -m unittest discover -s tests -v`. The synthetic checks exercise event/location counting, monthly coverage, ranking ties, current-capture selection, update/restoration, and a redistribution error that preserves the statewide total. Actual BigQuery job results remain the required runtime evidence.

## Recorded source evidence

NOAA/NCEI Storm Events is distributed through BigQuery public data. **Codex completed P0 Q1–Q3 on October 21, 2026**, in project `seis-732-david`, location **US**. These are historical profiling results, not observed P2 results or fixed acceptance thresholds for a later capture.

- Verified source: `bigquery-public-data.noaa_historic_severe_storms.storms_2024`; the nine requested fields had the expected types.
- Selected population: **885 source rows / 809 distinct event IDs**, across 80 county codes, four hazards, and April–September 2024.
- **39 event IDs repeat**, with no conflicts in the checked target county-code/hazard/start-time attributes within that subset. These checks support event-level aggregation within the selected population; additional diagnostics remain unexecuted.
- Q3 processed **5.06 MB** and billed **10 MB**, below the **1 GiB** per-query ceiling used for that execution.

Counts describe reported events and observed coverage. They do not prove reporting completeness, rank insured risk, or count independent storm systems. Source rows and distinct event counts remain separate measures.

## Prior work and attribution

This separate SEIS 732 repository builds on experience with NOAA ingestion, cleaning, normalization, and analytics preparation from [WeatherForge](https://github.com/DavidBraun777/WeatherForge). That collaborative SEIS 745 project credits **David Braun, Odin Lee, and Jannah ElNemr** in the [case study](https://www.dbraun.io/case-studies/weatherforge). This repository implements a separate BigQuery warehouse and reporting pipeline. It imports no earlier graded deliverables, source-data files or Git history. A future StormIQ application remains outside this semester plan.

Credit [NOAA/NCEI](https://www.ncei.noaa.gov/access/storm-events-database/) for the source data and Google for its BigQuery distribution. Commit SQL, documentation, diagrams, and compact aggregate evidence. Keep source extracts and credentials out of Git.
