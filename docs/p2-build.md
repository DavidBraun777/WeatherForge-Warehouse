# P2–P3 — Build, Serving, Reliability, Quality & Lineage

**David Braun · SEIS 732 · December 1–2, 2026 (America/Chicago)**

**P3 execution completed and verified December 2, 2026.** Published capture `p2_20261201_01` reports **809 events** across **3,840 monthly rows / 320 annual ranking rows**. The independent Raw-to-Serving check passed. The full same-input replay matched exactly; one test update changed the selected count **32 → 31**, and restoration returned **32** with zero full-output or Raw-input differences. [Final results](../evidence/p3_20261202_01/run-summary.json), [job metadata](../evidence/p3_20261202_01/job-metadata.json), and the [execution log](../evidence/p3_20261202_01/execution-log.json) preserve the observations. [Section 7](#observed-execution-limit-and-recovery) explains the billing-limit failure and successful recovery. **Part 4 / C2: N/A**, based on P1's Proficient rating.

**P2 execution record — completed and verified December 1, 2026.** At the P2 close, capture `p2_20261201_01` was `curated_ready`: 85,896 annual Raw rows, 885 eligible source rows, and 809 event facts. C1 and C2 both passed with zero violations. P3 subsequently published that same retained capture. The [October P0 evidence](../evidence/p0-feasibility-results.md) remains historical profiling; the results below were observed from this new retained capture.

**Executed code:** [`7e1613d73b05b165ab26c9d3a66ad4412699d60c`](https://github.com/DavidBraun777/WeatherForge-Warehouse/commit/7e1613d73b05b165ab26c9d3a66ad4412699d60c), the latest fetched PR #3 revision and the previously reviewed revision. No SQL changes or pipeline retries were needed. Compact evidence is retained as [run summaries and A/C/E](../evidence/p2_20261201_01/run-summary.json), [B diagnostics](../evidence/p2_20261201_01/acceptance-B-diagnostics.json), [D rankings](../evidence/p2_20261201_01/acceptance-D-rankings.json), and [job metadata](../evidence/p2_20261201_01/jobs.json). B, D, and job metadata are unmodified BigQuery JSON downloads; the run summary transcribes observed aggregate results. No source records or credentials are included.

Chandler's November 10 feedback confirms P0 approval, endorses event/location separation and complete-capture history, and recommends one working capture with reconciled counts. The [P1 feedback memo](p1-plan.md#change-memo-and-feedback-status) records the response and displayed C1 Advanced / C2 Proficient ratings. The supplied feedback requests no separate P1 resubmission.

## 1. Establish the input and run ingestion

### Question, scope, and input

**Audience:** an insurance analyst responsible for catastrophe preparedness in Minnesota. **Primary question:** Which Minnesota counties had the most distinct reported events for a selected hazard in 2024? Monthly distribution is the supporting question. These counts support selecting historical cases for investigation; they do not estimate insured exposure, claims, or risk.

P2 prepares event facts and dimensions for that report, retaining P1's source, scope, and grain. The analytical scope is **2024**, Minnesota state FIPS **27**, county-coded records (`cz_type = 'C'`), and **hail, thunderstorm wind, tornado, and flash flood**. Eligible records with invalid begin dates fail validation instead of silently leaving the population.

Raw preserves all annual rows for the nine P1 fields, including out-of-scope rows and location repetitions. This bounded full-year capture permits checking all occurrences of eligible event IDs and later investigating changes of scope.

| Item | Identifier or setting |
| --- | --- |
| Source | `bigquery-public-data.noaa_historic_severe_storms.storms_2024` |
| Execution/destination project; location | `seis-732-david`; **US** |
| Raw | `seis-732-david.wf_raw.storms_2024_capture` |
| Capture registry | `seis-732-david.wf_curated.dim_snapshot` |
| Curated dimensions | `seis-732-david.wf_curated.dim_county`, `dim_hazard`, `dim_date` |
| Curated fact | `seis-732-david.wf_curated.fact_event_snapshot` |
| Ingestion code | [sql/02_ingest.sql](../sql/02_ingest.sql) |
| Capture identifier | `p2_20261201_01`, confirmed unused and executed unchanged in all three scripts. |
| Scope / transformation versions | `mn_2024_county_four_hazards_v1` / `wf_event_v1` |

The nine fields are `event_id`, `state_fips_code`, `cz_type`, `cz_fips_code`, `cz_name`, `event_type`, `event_begin_time`, `event_end_time`, and `location_index`. Ingestion rechecks P0's observed STRING types except for the two DATETIME fields, preserves their values in Raw, and adds `snapshot_id`, UTC `captured_at`, and `source_table`.

**One Raw row** represents one annual-source row within the capture; it may be one of several locations for an event. Ingestion reads the nine fields once, then atomically appends that set and its registry record. An empty annual capture or reused ID is rejected. Permanent setup objects may be created before the transaction; a failed transaction must not register a partial Raw capture.

### Input execution record

| Record | Observed value |
| --- | --- |
| Operator, run date/time, timezone | Codex through David Braun’s authorized, signed-in **local Google Chrome** session; December 1, 2026. Pipeline ran **16:24:50–16:27:04 America/Chicago (CST, UTC−06:00)**. |
| Actual snapshot ID and `captured_at` | `p2_20261201_01`; **2026-12-01 22:24:56.172994 UTC** (16:24:56.172994 CST). |
| Ingestion job ID/link, location, maximum-bytes setting | [`job_wTkMKz_nXyFAnDc-56wim8SQfXJu`](https://console.cloud.google.com/bigquery?project=seis-732-david&ws=!1m5!1m4!1m3!1sseis-732-david!2sjob_wTkMKz_nXyFAnDc-56wim8SQfXJu!3sUS); **US**, GoogleSQL, **1,073,741,824 bytes**, Create session **OFF**. |
| Source-read estimate; actual processed/billed bytes | Exact nine-field source `SELECT` separately inspected: **5.26 MB** as displayed, below the cap; not separately executed. Actual source-read child processed **5,512,282** and billed **10,485,760 bytes**. Ingestion parent processed **25,032,210**, billed **83,886,080 bytes**. |
| Annual Raw rows; eligible Raw rows; eligible distinct IDs | **85,896; 885; 809**, respectively. The full annual capture contains **69,801** distinct nonblank normalized event IDs. |
| Source version/last-modified metadata | Public table metadata read at 22:29:17 UTC: created **2024-04-19 03:13:15.448000 UTC**, last modified **2026-12-01 04:19:18.962000 UTC**, 85,896 rows, 17,315,725 bytes. Job `job_ipLBu57Z2bvQu-U8SQQpP9d7DqCu`, US, processed/billed **0/0 bytes**. This post-capture metadata is not an immutable source version or NOAA correction time. |

**Preflight observations:** the nine requested fields matched: seven STRING fields and DATETIME for `event_begin_time` / `event_end_time`. Schema job `job_FLlr8Vl9jsl38uK43beTzjLwE-X2` completed at 16:23:34 CST (displayed processed/billed 10 MB/10 MB). Inventory job `job_7vi5SsPtaAOZzjKfZ5Bsiy9t6NyK` completed at 16:24:19 CST (20 MB/20 MB) and returned **zero** `wf_raw` / `wf_curated` datasets in US and `dataset_details = NULL`; there were therefore no existing target objects or registry entries there to reuse. Ingestion also checked the ID before writing. Saved query settings showed US and the 1 GiB cap; all three parent jobs report `session_id = NULL`.

The historical P0 counts were 85,896 annual rows, 885 selected rows, and 809 selected IDs. **They are not fixed P2 acceptance thresholds.** Exact-input reproduction depends on retaining this P2 Raw capture: the changing source may differ later, and the October aggregate counts cannot reconstruct its records. `captured_at` records warehouse observation time, not NOAA's correction time.

## 2. Build Curated at the intended grain

Run [sql/03_curate.sql](../sql/03_curate.sql) against the same retained Raw capture. It does not reread the public source.

**One Curated fact row** represents one distinct eligible reported event from the annual source as observed in one capture. The physical key is **`(snapshot_id, event_id)`**; the registry identifies the source and model versions. Each fact contributes `event_count = 1`. `source_row_count` separately records its supporting Raw occurrences.

| Rule | Treatment and purpose |
| --- | --- |
| Normalize fields | Trim event IDs, treat blanks as missing, parse state/county codes, and normalize county/zone and hazard case. Raw stays unchanged. |
| Establish eligibility | Preserve definitely outside-scope rows in Raw. Missing scope fields block curation only when eligibility remains unresolved. Invalid required fields in eligible rows also block curation. |
| Validate repeated IDs | Check reporting assignments across all annual occurrences of eligible IDs. Conflicting county, hazard, or begin-time assignments block the build. Collapse consistent occurrences only after validation; location repetitions add no event contributions. |
| Establish county identity | Use the five-digit state/county business code and a stable warehouse key: hexadecimal SHA256 of `county:` plus that code. Format checks do not establish membership in an independent county reference. |
| Resolve county labels | Use `UPPER(TRIM(cz_name))`; reject blank/missing or multiple canonical labels per county within the capture. Type 1 label updates between captures can change display spelling without changing old facts' county identity. |
| Preserve date meaning | Derive the begin date from source DATETIME without interpreting it as UTC. Populate the 2024 calendar; capture time is a separate UTC timestamp. |
| Preserve relationships/history | Each fact must match one county, hazard, date, and snapshot row. Shared-dimension changes and new facts commit together; earlier captures' facts remain intact. |
| Record readiness | Require a nonempty eligible population for this first P2 demonstration; investigate an empty result. Successful curation marks `curated_ready`, which does not publish a report or prove independent acceptance. |

### Counts and field trace

Observed script summaries and acceptance result set E reconcile the selected capture:

| Quantity | Observed value | Required explanation or relationship |
| --- | --- | --- |
| Annual Raw rows | **85,896** | Includes all selected-field annual rows. |
| Known outside-scope / indeterminate rows | **85,011 / 0** | Exclusions remain in Raw; unresolved eligibility must be zero. |
| Eligible Raw rows / invalid eligible rows | **885 / 0** | Eligible rows include location repetitions; unresolved invalid eligible records must be zero. |
| Eligible distinct event IDs | **809** | Independent expected fact count. |
| Curated fact rows / sum of `event_count` | **809 / 809** | Both equal the eligible distinct-ID count. |
| Sum of `source_row_count` | **885** | Equals eligible Raw rows. |
| Event rows after dimension joins | **809** | Equals fact rows; joins preserve one row per event. |

**Grain interpretation:** 85,896 = 85,011 excluded + 885 eligible + 0 indeterminate. The 885 eligible rows represent 809 events; **39 event IDs repeat**, contributing **76 additional source-row occurrences**. Those occurrences remain traceable through `source_row_count` and do not add event contributions. The facts cover **80 represented counties, four hazards, and six months**. County coverage is the source-represented set, not a complete statewide reference.

**Curation gates:** missing event IDs, invalid county codes, missing county names, invalid begin dates, conflicting annual assignments for eligible IDs, and conflicting county labels were each **zero**. The curation transaction committed; the registry became `curated_ready`, with `curated_at = 2026-12-01 22:26:13.755000 UTC`. This is a transaction timestamp, not the parent job completion time. No eligible defect was silently dropped or assertion bypassed.

| Trace stage | Actual field or rule | Evidence/status |
| --- | --- | --- |
| Source → Raw | `storms_2024.event_id` → unchanged `storms_2024_capture.event_id` for the selected snapshot. | All nine types matched; 85,896 annual rows persisted. Ingestion’s count assertion passed; C1 found zero Raw/registry metadata mismatches. |
| Raw → Curated | `NULLIF(TRIM(event_id), '')`; validate assignments, then produce one fact per snapshot/ID with `event_count = 1`. | E: **809 distinct IDs = 809 facts = 809 summed event contributions**; **885 supporting rows**. C2 also found zero event membership, assignment, or source-count differences. |
| Audience measure | Sum event contributions by county and hazard; add month for the supporting question. | The December 1 acceptance supplied an explicit-capture preview; [P3 Serving](#5-p3-serving-output) now provides the validated published report. |

## 3. Run and interpret two acceptance checks

Run [sql/04_acceptance.sql](../sql/04_acceptance.sql) after curation using the same ID. It inspects implemented Curated objects and independently derives expected membership and grouped counts from retained Raw.

| Risk and affected result | Check code | Expected result and why | Observed result | Interpretation/action |
| --- | --- | --- | --- | --- |
| Duplicate events, lost dimension matches, or join multiplication distort counts. | **C1 — Curated grain and relationships** | Zero invalid/duplicate fact keys, missing/multiple dimension matches, or inconsistent capture metadata; one unit contribution per event after joins. | **PASS; expected 0, observed 0** | All 10 C1 diagnostic metrics are zero. The 809 facts remain 809 rows after dimension joins and contribute 809 events. No corrective action required. |
| Events or assignments change between Raw and Curated, misstating county activity. | **C2 — Independent Raw-to-Curated reconciliation** | Zero unexplained event-membership/assignment or county/hazard/month differences; supporting counts reconcile. Equal grand totals alone cannot detect county misassignment. | **PASS; expected 0, observed 0** | All seven C2 diagnostic metrics are zero. Independent Raw membership, assignments, source-row support, and county/hazard/month counts match Curated; no corrective action required. |

C1/C2 above label the script's two checks, not the course's cumulative rubric criteria.

| Result set | Observed result and interpretation |
| --- | --- |
| **A — outcomes** | Two rows: C1 **PASS**, C2 **PASS**; each expected **0**, observed **0** violations. |
| **B — diagnostics** | All **17** metric rows inspected: 10 C1 and seven C2, each **0**. Full compact output is retained in the linked diagnostics JSON. |
| **C — grouped differences** | **Zero rows**; BigQuery displayed “There is no data to display.” No county/hazard/month count difference was found. Both subsequent ASSERT statements passed. |
| **D — ranking preview** | **24 rows** with ranks up to 5 per hazard, including ties. Full aggregate output retained; compact leading-county example below. This is an explicit-capture preview, not published Serving. |
| **E — counts/trace** | All counts in section 2 observed, including 39 repeated IDs, 76 additional occurrences, 80 counties, four hazards, six months, and **0 C1 / 0 C2** violations. |

| Hazard | Leading county (FIPS) | Reported events | County rank |
| --- | --- | ---: | ---: |
| flash flood | ST. LOUIS (27137) | 32 | 1 |
| hail | ST. LOUIS (27137) | 39 | 1 |
| thunderstorm wind | HENNEPIN (27053) | 31 | 1 |
| tornado | AITKIN (27001) | 3 | 1 |

Ranks use reported event contributions within capture `p2_20261201_01`. `RANK()` preserves ties: D contains six flash-flood rows, five hail rows, five thunderstorm-wind rows, and eight tornado rows. These are historical event counts, not estimates of insured risk.

### Execution jobs and script identity

All three complete scripts finished **DONE with no error**, serially, in US using GoogleSQL and no query session. Times below are December 1, 2026, **CST (UTC−06:00)**; exact UTC timestamps and bytes are preserved in [jobs.json](../evidence/p2_20261201_01/jobs.json).

| Stage and parent job | Start → end (CST) | Processed bytes | Billed bytes |
| --- | --- | ---: | ---: |
| Ingest: [`job_wTkMKz_nXyFAnDc-56wim8SQfXJu`](https://console.cloud.google.com/bigquery?project=seis-732-david&ws=!1m5!1m4!1m3!1sseis-732-david!2sjob_wTkMKz_nXyFAnDc-56wim8SQfXJu!3sUS) | 16:24:50.818 → 16:25:06.585 | 25,032,210 | 83,886,080 |
| Curate: [`job_H3vDdu32C22LffSv3lJ2YXPD3kQp`](https://console.cloud.google.com/bigquery?project=seis-732-david&ws=!1m5!1m4!1m3!1sseis-732-david!2sjob_H3vDdu32C22LffSv3lJ2YXPD3kQp!3sUS) | 16:25:46.165 → 16:26:27.915 | 26,840,135 | 503,316,480 |
| Accept: [`job_8XCi-0zjY9LgrKFNSabQXaCG6DcL`](https://console.cloud.google.com/bigquery?project=seis-732-david&ws=!1m5!1m4!1m3!1sseis-732-david!2sjob_8XCi-0zjY9LgrKFNSabQXaCG6DcL!3sUS) | 16:26:44.153 → 16:27:04.323 | 35,388,346 | 379,584,512 |

Parent totals cover the script; child figures below are included in them, not additional costs. Billed bytes include minimum billing units and therefore exceed processed bytes. The source-read estimate is the separately inspected SELECT estimate, not a claim that a whole-script dry run verified every statement.

| Relevant child result | Child job ID | Processed / billed bytes |
| --- | --- | ---: |
| Ingestion source read | `script_job_3f67d11c9642f792d89cac2788834752_8` | 5,512,282 / 10,485,760 |
| Ingestion summary | `script_job_bf0d42a7881d8dfb916af61db418036c_15` | 2,147,550 / 20,971,520 |
| Curation build gates | `script_job_d16610c2694fcb99a0aaa6810d2a8f83_9` | 88 / 10,485,760 |
| Curation summary | `script_job_4d485e215fa3738b2de0da8849c7bfc8_35` | 6,543 / 41,943,040 |
| Acceptance A | `script_job_e983a150116a42b16877a070957c869f_8` | 204 / 10,485,760 |
| Acceptance B | `script_job_d51888aa102280a8f0b63d73d02b7089_9` | 821 / 10,485,760 |
| Acceptance C | `script_job_61af2a54b4d11c05e5037b0eb04115b3_10` | 13,550 / 10,485,760 |
| Acceptance D | `script_job_b0304e10b5eca8e9449dfb7e8b808111_13` | 29,609 / 10,485,760 |
| Acceptance E | `script_job_500b5f7609d0695fb3635b151856e053_14` | 1,248,247 / 52,428,800 |

The complete file contents were pasted into the editor and their boundaries/capture IDs checked before running. Afterward, job `job_lVBj3ZhJRbm6QJN_76dkTmDZ9DLa` queried `region-us.INFORMATION_SCHEMA.JOBS_BY_USER` (displayed estimate **0 B**) for these exact job IDs. The stored query SHA256 values, after trimming outer whitespace, match the checked-out files at the executed commit:

| Script | Stored query characters | SHA256 of trimmed SQL |
| --- | ---: | --- |
| `02_ingest.sql` | 5,840 | `ecc7dfa7e9ead7361221b6b48e327c83cee1f6f088b300ad6a697d8eb6bdfe95` |
| `03_curate.sql` | 11,459 | `962b0f43c50f3c06535519e9e6ef4f6f7282f6966fd2b0d698eb480ba1bfecf2` |
| `04_acceptance.sql` | 13,958 | `70cbf50ea76a2e5dedae787a717252a9676d70dba6a9fdadafd578df1960ed4b` |

The latter two pastes omit the files’ final newline; trimmed hashes establish identical SQL content. Job metadata reports no session and no error for every retained parent/child. Job links require authorized project access; the aggregate files preserve the observations for review when temporary results expire.

## 4. Run order and retained P2 execution record

### Ordered execution

The operator needs authorized source reads, job execution in `seis-732-david`, and destination object creation/use permissions. Use **GoogleSQL**, location **US**, and **session mode/Create session disabled**. Run each file as one complete script. Permanent DDL is outside transactions; unhandled transaction errors roll back the transaction. Google's [multi-statement-query](https://docs.cloud.google.com/bigquery/docs/multi-statement-queries) and [transaction](https://docs.cloud.google.com/bigquery/docs/transactions) guidance describe these behaviors.

1. **Check source and cost settings.** Confirm schema using the source-schema query in [00_feasibility.sql](../sql/00_feasibility.sql). Separately inspect/dry-run the `SELECT` marked **SOURCE SELECT** in [02_ingest.sql](../sql/02_ingest.sql). Set Maximum bytes billed to **1,073,741,824**, or the lower course limit, in the actual client; a comment does not set it. Stop if the estimate exceeds the limit. A script dry run stops at the first DDL and does not validate the whole script.
2. **Choose one capture ID.** Inspect existing registry/Raw objects if present. Set the same unused `v_snapshot_id` in the ingestion, curation, acceptance, Serving, and Serving-check scripts. Use one operator; do not run the same capture concurrently.
3. **Run [02_ingest.sql](../sql/02_ingest.sql).** It creates missing setup objects and atomically appends Raw plus registry metadata, rejecting reused IDs. Save the capture metadata, counts, and job details in section 1. If suitable Raw already exists, document and reuse that capture instead of recreating it solely for evidence.
4. **Run [03_curate.sql](../sql/03_curate.sql).** Save its `build_gates` child result, final summary, and job details. Resolve failed gates without discarding evidence. It refuses existing facts or a completed capture. Retry only when status remains `raw_ready` and no facts exist; document the reason and any versioned code correction.
5. **Run [04_acceptance.sql](../sql/04_acceptance.sql).** Save and interpret A–E as applicable in sections 2–3. This reads persistent Raw/Curated objects and creates only temporary work tables. Repeating acceptance is not the formal full-pipeline same-input rerun required by P3.
6. **Run [05_serving.sql](../sql/05_serving.sql), then [06_serving_check.sql](../sql/06_serving_check.sql).** These add the report views and independently check their selected-capture results against retained Raw. Save expected/observed values and differences in section 6. For the existing completed P2 capture, start at step 5; do not ingest or curate it again.
7. **Run the isolated reliability demonstration.** Run [07_prepare_reliability.sql](../sql/07_prepare_reliability.sql), then the [four reliability phases](#frozen-input-and-reproducible-replay) in section 7, each as separate build, validation, and record jobs. Keep the copied input frozen during the two complete replays. Perform the one-row update and restoration only in the test Raw table.
8. **Publish only after acceptance, Serving, and reliability checks pass.** Run [10_publish.sql](../sql/10_publish.sql), which applies the publication gate. Record its outcome and the current report's selected capture. A candidate view permits validation before publication; a current view must select only a published complete compatible capture.
9. **Export, review, and submit the committed evidence.** Run [11_evidence.sql](../sql/11_evidence.sql) for final compact results and the [job-metadata query](../evidence/p3_20261202_01/job-metadata.sql) for execution provenance. Retain the outputs and use the repository URL, final evidence commit link/identifier, and `docs/p2-build.md` in Canvas. Bring that same commit to the December 3 discussion.

### Changes, retention, and next step

Ingestion appends a new complete capture; curation inserts/updates shared dimensions, appends its facts, and updates readiness. County labels follow Type 1 spelling policy, so historical spelling is not promised. No P2 script replaces earlier captures or marks a capture published. Retain Raw, registry metadata, and earlier facts. Save compact aggregates and relevant job references before transient query results expire; keep source extracts and credentials out of Git.

A new source extraction receives a new capture ID. A fresh extraction is not the same retained input. Preserve this completed capture and use its retained Raw data for downstream checks; do not rerun ingestion with this ID.

**Execution exceptions and fixes:** the initially locked Mac caused a local display/control interruption; David unlocked it and the existing Chrome session was used. A preliminary project-wide `region-us.INFORMATION_SCHEMA.TABLES` query was denied during validation for metadata list/get permissions and was **not executed**. Narrowing the existing-state check to `SCHEMATA` succeeded and found neither target dataset. Source-schema access, destination creation, and all pipeline jobs then succeeded. No SQL fix, bypassed assertion, capture overwrite, or pipeline retry was required. The earlier preparation-only connection limitation no longer applies to this run.

**P2 limitations recorded December 1:** P2 established one successfully retained and reconciled capture. At that point, formal full-pipeline rerun, controlled change/restoration, and Serving publication had not been performed; the completed P3 results appear below. The optional history test was not required. One year’s reported events and source-represented counties do not establish complete reporting, insured risk, or an independently validated geographic reference. Source last-modified metadata does not identify the timing of an individual NOAA correction.

**P2 handoff recorded December 1:** build the county/hazard/month Serving output for an explicitly selected validated capture and reconcile it to these facts. Add publication, formal same-input rerun, changed-input/correction/history demonstrations, and completed lineage evidence. Aggregate captures separately; never mix latest rows per event or sum event contributions across captures.

**AI/tool accountability:** ChatGPT prepared SQL and documentation from this project's P0/P1 evidence/model, Chandler's supplied feedback, and the P2 brief. Project-specific decisions preserve location rows in Raw, validate event assignments, retain complete captures, and independently check the county-event measure. David remains responsible for understanding and reviewing these choices. Codex performed the actual run and result inspection through David’s authorized local Chrome session; this note does not claim David manually executed the queries. The recorded BigQuery results are separated from the local syntax/synthetic checks below; neither establishes P3 history behavior.

**Local verification, December 1:** all three scripts parsed in the BigQuery dialect without fallback commands. The [12 local tests](../tests/test_p2_sql_logic.py) passed using SQLGlot 30.36.0 and DuckDB 2.0.1. They execute the actual curation and acceptance SQL after dialect/scripting adaptation against synthetic records. Cases cover repeated locations, unresolved eligibility, conflicting annual assignments/labels, invalid dates/provenance, capture overwrite refusal, dimension fanout/missing matches, incorrect source-row trace, and a county-assignment swap that preserves aggregate totals. Install [tests/requirements.txt](../tests/requirements.txt), then run `python -m unittest discover -s tests -v` from the repository root. These checks do not establish BigQuery runtime, transaction behavior, permissions, costs, or current NOAA results.

**P2 run-instruction verification: completed.** The P2 sequence, actual settings, full scripts, registry transitions, curation gates, and A–E outputs were checked against the December 1 run. [PR #3](https://github.com/DavidBraun777/WeatherForge-Warehouse/pull/3) was merged on December 2. The following P3 sections separately record the implementation and its execution status.


## 5. P3 Serving output

**Audience and question:** an insurance analyst investigating which Minnesota counties had the most distinct reported events for each selected hazard in 2024. Annual rankings answer that question; monthly counts support examination of the timing. The source, scope, event grain, and measure retain the P1/P2 definitions.

[05_serving.sql](../sql/05_serving.sql) defines these objects in `seis-732-david.wf_serving`:

| View | One row means / selection |
| --- | --- |
| `v_county_hazard_month` | One snapshot, represented county, selected hazard, and 2024 calendar month. Candidate snapshots must be compatible and `curated_ready` or `published`. |
| `v_county_hazard_rank` | One snapshot, represented county, and selected hazard for 2024, with annual `reported_events` and `county_rank`. |
| `v_current_county_hazard_month` | Monthly rows for one latest published compatible complete capture. |
| `v_current_county_hazard_rank` | Annual rankings for that same selection rule. |

The monthly view includes all 12 months and four hazards for each county represented by eligible events in the selected capture. Zero `reported_events` means zero recorded eligible events in that group; it does not establish complete observation or an independently validated statewide county list. Annual counts sum the monthly counts. `RANK()` gives equal totals equal rank; county code supplies stable display ordering without breaking ties.

Current selection orders whole compatible published captures by `captured_at DESC, snapshot_id DESC`. It never selects a separate latest row per event. Counts must not be summed across captures. Report rows contain stable snapshot identity and business values; operational timestamps stay in capture metadata.

**Observed publication:** [10_publish.sql](../sql/10_publish.sql) reran acceptance and the Serving check before publishing `p2_20261201_01`. The current report selects that single capture: **80 represented counties × 4 hazards × 12 months = 3,840 monthly rows**, **320 annual county/hazard rows**, and **809 events**. ST. LOUIS leads flash flood with 32 events; LAKE and MOWER retain their tied third rank at 4. The [final export](../evidence/p3_20261202_01/run-summary.json) records the selected capture and leading counties.

### Trace extended from P2

**Serving `reported_events` sums Curated `fact_event_snapshot.event_count` by county, hazard, and event-begin month within one snapshot.** The county, hazard, and month come through the fact's validated dimension keys. Each distinct eligible normalized Raw `event_id` produces one fact with `event_count = 1`; repeated source locations contribute only to `source_row_count`. Annual Serving counts sum those monthly event contributions. This extends section 2's `event_id → event_count` explanation through the audience's report.

## 6. P3 independent report check and execution evidence

[06_serving_check.sql](../sql/06_serving_check.sql) calculates expected event membership and county/hazard/month counts directly from retained Raw, independently of Serving. It compares the selected capture's total, every monthly group, annual counts/ranks, and duplicate report keys. Group comparisons detect county redistribution that an unchanged statewide total could miss.

**Selected important number:** statewide `SUM(reported_events)` for the one selected capture. The executable upstream query calculates the expectation each time; 809 is an observed result, not a permanent acceptance threshold.

| Check or trace | Expected | Observed |
| --- | --- | --- |
| Independent Raw event total versus Serving total | Equal | **809 / 809; PASS** |
| Monthly group differences | 0 | **0** |
| Annual count/rank differences | 0 | **0** |
| Duplicate monthly / annual keys | 0 / 0 | **0 / 0** |
| Monthly report rows | 12 × 4 × represented counties | **3,840 expected / 3,840 observed** |
| Raw → Curated → Serving | Distinct eligible IDs = facts = event contributions = Serving events | **885 eligible Raw rows; 809 distinct IDs = 809 facts = 809 contributions = 809 Serving events** |

The actual [report-check result](../evidence/p3_20261202_01/report-check.json) and [lineage trace](../evidence/p3_20261202_01/lineage-trace.json) preserve those observations. No unexpected report difference was found. The **885-versus-809** comparison exposes a consequential source constraint: counting Raw occurrences instead of events would add **76** contributions from repeated locations. The chosen event grain preserves the intended measure.

### Execution record and code identity

Codex executed the work through David's authorized browser session on **December 2, 2026**. Preflight began at **15:20:59 CST**; Serving creation began at **15:23:57**; publication completed at **16:02:47**; final evidence export completed at **16:03:25**. Jobs used **US**, **session mode OFF**, and **Maximum bytes billed = 1,073,741,824**. The browser defaults were restored afterward. The initial browser interruption was resolved before the successful report check.

| Executed stage | Parent job | Observed result |
| --- | --- | --- |
| Serving creation | `job_1MsPnS6vQ-3-A40Fv7h0_XGQNyZu` | SUCCESS; four report views created |
| Independent report check | `job_CM3NOCsJaM5X6NZamutPHzMLaBB8` | PASS; 809 events, 3,840 monthly rows, zero differences |
| Frozen input and procedures | `job_3uoZNYUFB8970ytx4yV56iYmmdps` | SUCCESS; 85,896 rows preserved for replay |
| Baseline record | `job_5hNtwckj1GKBMun9-YwfZvCGI_V-` | SUCCESS; validated baseline saved |
| Same-input rerun record | `job_AZBZZwxV0H6IIiu2tmiMUcdABC1x` | SUCCESS; full monthly and annual equality |
| Changed-input record | `job_lkHDt5bh5h2_hYN99As4rUEt2VRy` | SUCCESS; predicted 808 events and one monthly cell reduced by 1 |
| Restored-input record | `job_x35VRO0QuRhfh5Agd_crUeiUWqyc` | SUCCESS; full Serving equality and exact Raw restoration |
| Publication | `job_iI7BM07jX2pcItnRN_NzvwB2Xusb` | SUCCESS; one current published capture, 809 events |
| Final evidence export | `job_WeV-BtSdKnqHMdyzmbqDLIY2kAjM` | SUCCESS; compact observations retained |

The build and validation jobs between the record steps also succeeded. The [execution log](../evidence/p3_20261202_01/execution-log.json) maps scripts to jobs; [job metadata](../evidence/p3_20261202_01/job-metadata.json), produced by the saved [metadata query](../evidence/p3_20261202_01/job-metadata.sql), supplies exact UTC times, processed/billed bytes, errors, and query hashes. The [final evidence query](../sql/11_evidence.sql) produced [run-summary.json](../evidence/p3_20261202_01/run-summary.json), including all four phases, full-row comparisons, restored input, and published output.

Each separated validation billed **799,014,912 bytes (762 MiB)**; publication billed **882,900,992 bytes (842 MiB)**. Every successful parent job remained below the unchanged 1 GiB cap.

**SQL identity:** [code-verification.json](../evidence/p3_20261202_01/code-verification.json) confirms that all **18 file-backed job queries** match their recorded execution files after trimming outer whitespace. Original executed versions of the three phase-build scripts are retained in [executed/](../evidence/p3_20261202_01/executed); their final runnable versions add only the prerequisite assertions shown in [added-guards.diff](../evidence/p3_20261202_01/added-guards.diff). The transformations, numeric update, and restoration are unchanged. Those three added assertions independently passed read-only job `job_TxkGND6XY-TycLXXYYtS2fFEfRg3`; its [SQL](../evidence/p3_20261202_01/phase-guards.sql) and [PASS result](../evidence/p3_20261202_01/phase-guards.json) are retained. The failed combined script remains available at [commit 2b42bf6](https://github.com/DavidBraun777/WeatherForge-Warehouse/blob/2b42bf6d64356e12279cce88bdacf2967ac9bc1b/sql/08_run_reliability.sql); it is no longer the run path.

**Separate local verification, December 2:** all **13 generated SQL/manifest files reproduced byte-for-byte**, and all **15 synthetic fixture tests passed**. [local-validation.txt](../evidence/p3_20261202_01/local-validation.txt) retains the commands and results. These local checks cover additional logic cases and generation consistency; the BigQuery results above establish actual execution, costs, replay, change, and restoration.

## 7. P3 same-input rerun, update, and restoration

### Frozen input and reproducible replay

P2 rejects capture-ID reuse and completed-capture replacement. The reliability workflow preserves those guards and uses disposable `wf_p3_test_raw`, `wf_p3_test_curated`, `wf_p3_test_serving`, and `wf_p3_test_evidence` namespaces. [07_prepare_reliability.sql](../sql/07_prepare_reliability.sql) freezes the nine source fields from retained capture `p2_20261201_01` in `seis-732-david.wf_p3_test_evidence.frozen_storms_2024`, checking both values and repeated-row counts against the original. This replays retained source observations; it does not reread NOAA's changing public table.

The [generated reliability scripts](../sql/08_reliability), produced by [scripts/build_p3_reliability.py](../scripts/build_p3_reliability.py), reuse the pipeline logic with test ID `p3_replay_20261202_01`. For a fresh run, execute **build → validate → record** for each phase, with each file a separate complete BigQuery job under the same 1 GiB cap:

| Phase | Build | Validate | Record and compare |
| --- | --- | --- | --- |
| Baseline | [01_baseline_build.sql](../sql/08_reliability/01_baseline_build.sql) | [validate.sql](../sql/08_reliability/validate.sql) | [02_baseline_record.sql](../sql/08_reliability/02_baseline_record.sql) |
| Full same-input rerun | [03_rerun_build.sql](../sql/08_reliability/03_rerun_build.sql) | [validate.sql](../sql/08_reliability/validate.sql) | [04_rerun_record.sql](../sql/08_reliability/04_rerun_record.sql) |
| One-row change | [05_change_build.sql](../sql/08_reliability/05_change_build.sql) | [validate.sql](../sql/08_reliability/validate.sql) | [06_changed_record.sql](../sql/08_reliability/06_changed_record.sql) |
| Restore original value | [07_restore_build.sql](../sql/08_reliability/07_restore_build.sql) | [validate.sql](../sql/08_reliability/validate.sql) | [08_restored_record.sql](../sql/08_reliability/08_restored_record.sql) |

The rerun clears only the disposable test capture's Raw/facts/registry, then repeats ingestion and curation from identical frozen input. Validation runs acceptance, Serving, and the independent report check; recording requires a successful validation tied to the current build. Full rows remain in `phase_monthly` and `phase_annual`; `phase_summary` retains the trace, and `equality_checks` compares values and multiplicity. The same snapshot ID and all report columns are compared; operational timestamps are not report columns. Production Raw and Curated captures are not reset or edited.

**Record-step recovery:** baseline evidence refuses replacement, and phase record scripts insert phase/equality rows before some final assertions. If a record job fails after an insert, inspect those saved rows before rerunning; these record steps are not retry-idempotent.

### Observed execution limit and recovery

Initial combined job [`job_lwNiJECNRFYP8NNptOiRLV5HgLbo`](https://console.cloud.google.com/bigquery?project=seis-732-david&ws=!1m5!1m4!1m3!1sseis-732-david!2sjob_lwNiJECNRFYP8NNptOiRLV5HgLbo!3sUS) stopped at `check_report` under the **1 GiB maximum-bytes-billed limit**. It had billed **1,050,673,152 bytes (1,002 MiB)**, leaving **23,068,672 bytes (22 MiB)**; the next statement required **52,428,800 bytes (50 MiB)**. Test ingestion and curation had completed, but **no controlled input update had been reached**. This failure was not counted as passing reliability evidence.

The correction separated build, validation, and recording into bounded jobs. **US location, session mode OFF, and the 1 GiB cap stayed unchanged.** Recovery reused completed ingestion/curation, then successfully ran `validate.sql` and `02_baseline_record.sql` before the full rerun, change, and restoration phases. Consequently, `01_baseline_build.sql` was not separately executed in this run. Every subsequent phase job succeeded. The observed recovery preserved the data rules, retained baseline evidence, and respected the original per-job cap.

### One-row numeric update: prediction and observed trace

The selected annual-singleton event belonged to **ST. LOUIS (27137), flash flood, June 2024**, whose baseline count was **32**. Its original code and group were saved in `wf_p3_test_evidence.change_target`; the [final summary](../evidence/p3_20261202_01/run-summary.json) exports a stable SHA256 identifier for that event. `state_fips_code` is a numeric code stored as STRING. The test `UPDATE` changed exactly one Raw value from `'27'` to `'55'`, simulating departure from Minnesota scope. The county remained represented. This was a controlled test, not an observed NOAA correction.

After the update, only the disposable capture's facts/readiness were cleared, then curation, acceptance, Serving, and the report check were rerun. **The input was not reloaded**, so the changed value reached the downstream layers. A second `UPDATE` restored the exact original literal, followed by the same downstream steps.

| Measure | Predicted baseline → changed → restored | Observed |
| --- | --- | --- |
| Chosen Raw numeric state code | `'27'` → `'55'` → `'27'` | **`'27'` → `'55'` → `'27'`** |
| Annual test Raw rows | 85,896 → 85,896 → 85,896 | **85,896 → 85,896 → 85,896** |
| Eligible Raw occurrences / summed Curated `source_row_count` | 885 → 884 → 885 | **885 → 884 → 885** |
| Chosen event's Curated rows / event contribution | 1 → 0 → 1 | **1 → 0 → 1** |
| Curated event count / Serving total | 809 → 808 → 809 | **809 → 808 → 809** |
| St. Louis flash flood, June 2024 | 32 → 31 → 32 | **32 → 31 → 32** |
| St. Louis annual flash-flood count | 32 → 31 → 32 | **32 → 31 → 32; rank remained 1** |
| Same-input replay differences, monthly / annual | 0 / 0 | **0 / 0; 3,840 monthly and 320 annual rows matched exactly** |
| Restored-output differences from baseline, monthly / annual | 0 / 0 | **0 / 0; full values and multiplicity matched** |
| Restored nine-field Raw input differences | 0 | **0; values and repeated-row counts matched frozen input** |

The prediction was saved before the update and matched the observed change. The complete same-input rerun retained **885 eligible rows, 809 events, and 32 selected-group events**. Exactly **one monthly cell decreased by 1** during the changed phase. The monthly and annual comparisons each show **two differing row values**: the old row and its replacement, not two changed groups. No ranking changed in this selected case.

**Restoration passed:** the input value and Curated event returned, Serving matched the baseline exactly, and `restored_input_check` found zero differing Raw row values. The [run summary](../evidence/p3_20261202_01/run-summary.json) records baseline at **15:51:22 CST**, same-input rerun at **15:54:24**, changed input at **15:57:53**, and restored input at **16:01:13**. These are result-record times; job start/end times are in the metadata.

Emergency [09_restore_test.sql](../sql/09_restore_test.sql) was **not needed**. For a future interruption after mutation, it restores the saved input value and rebuilds Curated; follow it with [validate.sql](../sql/08_reliability/validate.sql) and [08_restored_record.sql](../sql/08_reliability/08_restored_record.sql), inspecting existing record rows before repeating a record step.

## 8. P3 history applicability, limits, and submission

**Part 4 / rubric C2: N/A.** The [P1 feedback record](p1-plan.md#change-memo-and-feedback-status) explicitly reports **C2 — History/shared-meaning plan: Proficient**. Part 4 applies only when the current C2 rating is Developing. The P2 SQL check also named `C2` is a separate independent-reconciliation check.

The controlled update demonstrated reliability in a disposable copy; it does not establish a real historical NOAA correction or event-time history. Production follows P1's retained complete-capture plan, with one current published capture. County display-label spelling remains Type 1. The optional Part 4 test and P1's separate synthetic county-reassignment history fixture were not performed; no such history demonstration is claimed.

**Submission readiness: P3 execution and evidence are complete for David's review.** Commit the final code and saved results with this note, then submit the repository URL, final evidence commit link or short identifier, and **`docs/p2-build.md`** in Canvas. Bring that same work to the **December 3** discussion. Use the final evidence commit, not the earlier preparation-only commit.

**P3 accountability:** ChatGPT/Codex prepared and checked the implementation, executed the recorded BigQuery jobs through David's authorized browser session, diagnosed the billing-limit failure, and inspected restoration and publication. David remains responsible for explaining event/location grain, the Serving row definition, the independent check, and why the one-row test changes and restores the report. No manual execution by David is implied.
