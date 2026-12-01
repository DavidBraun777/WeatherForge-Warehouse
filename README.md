# WeatherForge Warehouse

**David Braun · SEIS 732 · P2 executed and verified in BigQuery · P0 approved**

WeatherForge Warehouse proposes a historical storm-event dashboard for **an insurance analyst responsible for catastrophe preparedness in Minnesota**. County, hazard, and month comparisons would help shortlist historical cases for investigation and preparedness exercises. This is a classroom use-case hypothesis; insurer demand and business benefit have not been validated.

## Current milestone: P2

Start with the [P2 build note](docs/p2-build.md): it records the executed ingestion, curation, and acceptance scripts, actual BigQuery jobs and settings, and reconciled counts for capture `p2_20261201_01`. **P2 is ready for David’s review and submission:** the December 1, 2026 build retained 85,896 annual Raw rows and produced 809 Curated event facts from 885 eligible source rows. Both acceptance checks passed with zero violations.

The [P1 plan](docs/p1-plan.md) defines the event grain, dimensional model, and history behavior. Chandler's November 10 feedback confirms P0 approval and rates the shown P1 criteria **C1 Advanced** and **C2 Proficient**. He recommends one complete capture with reconciled event counts and a clearer account of which pieces work.

| Component | Current evidence |
| --- | --- |
| P0 source feasibility | Executed October 21, 2026; dated results retained below. |
| P1 model and history plan | Assessed by Chandler; feedback recorded in the plan. |
| P2 Raw and Curated | Executed December 1, 2026 in `seis-732-david` / `US`: 85,896 annual Raw rows; 885 eligible source rows; 809 event facts; capture `p2_20261201_01` is `curated_ready`. |
| P2 acceptance | C1 Curated grain/relationships and C2 independent Raw-to-Curated reconciliation both PASS with zero violations. All 17 diagnostic metrics are zero; grouped differences are empty. |
| P3 Serving, publication, rerun, and correction/history demonstrations | Planned; a `curated_ready` capture is not a published report. |

**Primary question:** Which Minnesota counties had the most distinct reported events for a selected hazard in 2024?

**Supporting question:** How were those events distributed across the months of 2024?

The scope remains **2024**, Minnesota state FIPS **27**, county-coded records (`cz_type = 'C'`), and **hail, thunderstorm wind, tornado, and flash flood**. David's October 28 direction adds a history requirement: show corrected totals and compare them with an earlier captured version.

The proposed model preserves one fact per reported event per successful capture. Repeated source locations do not become additional events. A report selects one published capture; a comparison aggregates two captures separately. Version history will begin with source states the warehouse actually retains.

David's longer-term WeatherForge goals include weather-related alerts and forecasting insurance claims. This semester's contribution is a bounded historical dashboard and trustworthy warehouse foundation. The current source does not establish live conditions, claims, insured exposure, or forecast accuracy.

## Project files

| File | Purpose |
| --- | --- |
| [docs/p2-build.md](docs/p2-build.md) | P2 run order, object and grain definitions, observed execution and acceptance results, field trace, and P3 boundary |
| [sql/02_ingest.sql](sql/02_ingest.sql) | Preserve one full annual nine-field Raw capture and its registry record |
| [sql/03_curate.sql](sql/03_curate.sql) | Validate captured input and build event facts with dimensions |
| [sql/04_acceptance.sql](sql/04_acceptance.sql) | Check Curated grain/joins and independently reconcile Raw events to Curated counts |
| [tests/test_p2_sql_logic.py](tests/test_p2_sql_logic.py) | Local synthetic checks of the SQL logic; these do not replace BigQuery execution |
| [docs/p1-plan.md](docs/p1-plan.md) | P1 model/history decisions, observed grain evidence, and November 10 feedback memo |
| [docs/model.svg](docs/model.svg) | Event snapshot fact, dimensions, keys, measures, and relationships |
| [sql/01_source_profile.sql](sql/01_source_profile.sql) | Focused reproduction of the P0 grain check and additional unexecuted diagnostics |
| [docs/p0-feasibility.md](docs/p0-feasibility.md) | P0 proposal and need-to-source fit |
| [sql/00_feasibility.sql](sql/00_feasibility.sql) | Original read-only Q1–Q3 feasibility checks |
| [evidence/p0-feasibility-results.md](evidence/p0-feasibility-results.md) | Recorded BigQuery metadata, results, query jobs, and costs |

## Recorded source evidence

NOAA/NCEI Storm Events is distributed through BigQuery public data. **Codex completed P0 Q1–Q3 on October 21, 2026**, in project `seis-732-david`, location **US**. These are historical profiling results, not observed P2 results or fixed acceptance thresholds for a later capture.

- Verified source: `bigquery-public-data.noaa_historic_severe_storms.storms_2024`; the nine requested fields had the expected types.
- Selected population: **885 source rows / 809 distinct event IDs**, across 80 county codes, four hazards, and April–September 2024.
- **39 event IDs repeat**, with no conflicts in the checked target county-code/hazard/start-time attributes within that subset. These checks support event-level aggregation within the selected population; additional diagnostics remain unexecuted.
- Q3 processed **5.06 MB** and billed **10 MB**, below the **1 GiB** per-query ceiling used for that execution.

Counts describe reported events and observed coverage. They do not prove reporting completeness, rank insured risk, or count independent storm systems. Source rows and distinct event counts remain separate measures.

## Review and submission

David supplied Chandler's November 10 Canvas feedback on December 1. The [P1 feedback memo](docs/p1-plan.md#change-memo-and-feedback-status) now records the approval, endorsed event/location separation and complete-capture history approach, and the requested implementation clarity. No peer feedback has been supplied for this update. The feedback does not request a separate P1 resubmission.

For P2, review the [executed build and evidence](docs/p2-build.md), then submit the repository URL plus the final evidence commit’s link or short identifier in Canvas, identifying `docs/p2-build.md`. The executed SQL is unchanged from commit `7e1613d73b05b165ab26c9d3a66ad4412699d60c`; use the later commit containing the observed evidence for submission. PR #3 remains unmerged; David handles review, the merge decision, and Canvas submission.

```text
Repository: https://github.com/DavidBraun777/WeatherForge-Warehouse
P2 build note: docs/p2-build.md
Evidence commit: git log -1 --format=%H -- docs/p2-build.md (on p2-working-pipeline)
```

The repository is public. P0 approval and P1 assessment do not establish P2 completion. AI/tool assistance and verification are disclosed in each milestone's note.

## Prior work and attribution

This separate SEIS 732 repository builds on experience with NOAA ingestion, cleaning, normalization, and analytics preparation from [WeatherForge](https://github.com/DavidBraun777/WeatherForge). That collaborative SEIS 745 project credits **David Braun, Odin Lee, and Jannah ElNemr** in the [case study](https://www.dbraun.io/case-studies/weatherforge). This repository adds new BigQuery profiling and warehouse planning; it imports no earlier graded deliverables, source-data files, or Git history. A future StormIQ application remains outside this semester plan.

Credit [NOAA/NCEI](https://www.ncei.noaa.gov/access/storm-events-database/) for the source data and Google for its BigQuery distribution. Commit SQL, documentation, diagrams, and compact aggregate evidence. Keep source extracts and credentials out of Git.
