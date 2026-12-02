# P2 — Working Ingestion, Curation & Acceptance Checks

**David Braun · SEIS 732 · December 1, 2026 (America/Chicago)**

**BigQuery execution: completed and verified December 1, 2026.** Capture `p2_20261201_01` is `curated_ready`: 85,896 annual Raw rows, 885 eligible source rows, and 809 event facts. C1 and C2 both passed with zero violations. P2 is ready for David’s review and submission. The [October P0 evidence](../evidence/p0-feasibility-results.md) remains historical profiling; the results below were observed from this new retained capture.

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
| Audience measure | Sum event contributions by county and hazard; add month for the supporting question. | Acceptance supplies an explicit-capture preview. Formal Serving and published rankings remain **planned for P3**. |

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

## 4. Make the run reproducible and record the next step

### Ordered execution

The operator needs authorized source reads, job execution in `seis-732-david`, and destination object creation/use permissions. Use **GoogleSQL**, location **US**, and **session mode/Create session disabled**. Run each file as one complete script. Permanent DDL is outside transactions; unhandled transaction errors roll back the transaction. Google's [multi-statement-query](https://docs.cloud.google.com/bigquery/docs/multi-statement-queries) and [transaction](https://docs.cloud.google.com/bigquery/docs/transactions) guidance describe these behaviors.

1. **Check source and cost settings.** Confirm schema using the source-schema query in [00_feasibility.sql](../sql/00_feasibility.sql). Separately inspect/dry-run the `SELECT` marked **SOURCE SELECT** in [02_ingest.sql](../sql/02_ingest.sql). Set Maximum bytes billed to **1,073,741,824**, or the lower course limit, in the actual client; a comment does not set it. Stop if the estimate exceeds the limit. A script dry run stops at the first DDL and does not validate the whole script.
2. **Choose one capture ID.** Inspect existing registry/Raw objects if present. Set the same unused `v_snapshot_id` in all three scripts. Use one operator; do not run the same capture concurrently.
3. **Run [02_ingest.sql](../sql/02_ingest.sql).** It creates missing setup objects and atomically appends Raw plus registry metadata, rejecting reused IDs. Save the capture metadata, counts, and job details in section 1. If suitable Raw already exists, document and reuse that capture instead of recreating it solely for evidence.
4. **Run [03_curate.sql](../sql/03_curate.sql).** Save its `build_gates` child result, final summary, and job details. Resolve failed gates without discarding evidence. It refuses existing facts or a completed capture. Retry only when status remains `raw_ready` and no facts exist; document the reason and any versioned code correction.
5. **Run [04_acceptance.sql](../sql/04_acceptance.sql).** Save and interpret A–E as applicable in sections 2–3. This reads persistent Raw/Curated objects and creates only temporary work tables. Repeating acceptance is not the formal full-pipeline same-input rerun required by P3.
6. **Review evidence and submit.** This guide has been checked against the successful run. Review the observed evidence and executed-code revision. David can submit the repository URL and evidence commit link/short ID in Canvas, identifying `docs/p2-build.md`; merging and Canvas submission remain his actions. The evidence commit is the commit containing this completed note and `evidence/p2_20261201_01/` (retrieve with `git log -1 --format=%H -- docs/p2-build.md` on this branch); the final handoff provides its exact link.

### Changes, retention, and next step

Ingestion appends a new complete capture; curation inserts/updates shared dimensions, appends its facts, and updates readiness. County labels follow Type 1 spelling policy, so historical spelling is not promised. No P2 script replaces earlier captures or marks a capture published. Retain Raw, registry metadata, and earlier facts. Save compact aggregates and relevant job references before transient query results expire; keep source extracts and credentials out of Git.

A new source extraction receives a new capture ID. A fresh extraction is not the same retained input. Preserve this completed capture and use its retained Raw data for downstream checks; do not rerun ingestion with this ID.

**Execution exceptions and fixes:** the initially locked Mac caused a local display/control interruption; David unlocked it and the existing Chrome session was used. A preliminary project-wide `region-us.INFORMATION_SCHEMA.TABLES` query was denied during validation for metadata list/get permissions and was **not executed**. Narrowing the existing-state check to `SCHEMATA` succeeded and found neither target dataset. Source-schema access, destination creation, and all pipeline jobs then succeeded. No SQL fix, bypassed assertion, capture overwrite, or pipeline retry was required. The earlier preparation-only connection limitation no longer applies to this run.

**Current limitations:** P2 establishes one successfully retained and reconciled capture. Formal full-pipeline same-input rerun, changed-input/correction/history demonstrations, and Serving publication have not been performed. One year’s reported events and source-represented counties do not establish complete reporting, insured risk, or an independently validated geographic reference. Source last-modified metadata does not identify the timing of an individual NOAA correction.

**Next concrete P3 step:** build the county/hazard/month Serving output for an explicitly selected validated capture and reconcile it to these facts. Add publication, formal same-input rerun, changed-input/correction/history demonstrations, and completed lineage evidence. Aggregate captures separately; never mix latest rows per event or sum event contributions across captures.

**AI/tool accountability:** ChatGPT prepared SQL and documentation from this project's P0/P1 evidence/model, Chandler's supplied feedback, and the P2 brief. Project-specific decisions preserve location rows in Raw, validate event assignments, retain complete captures, and independently check the county-event measure. David remains responsible for understanding and reviewing these choices. Codex performed the actual run and result inspection through David’s authorized local Chrome session; this note does not claim David manually executed the queries. The recorded BigQuery results are separated from the local syntax/synthetic checks below; neither establishes P3 history behavior.

**Local verification, December 1:** all three scripts parsed in the BigQuery dialect without fallback commands. The [12 local tests](../tests/test_p2_sql_logic.py) passed using SQLGlot 30.36.0 and DuckDB 2.0.1. They execute the actual curation and acceptance SQL after dialect/scripting adaptation against synthetic records. Cases cover repeated locations, unresolved eligibility, conflicting annual assignments/labels, invalid dates/provenance, capture overwrite refusal, dimension fanout/missing matches, incorrect source-row trace, and a county-assignment swap that preserves aggregate totals. Install [tests/requirements.txt](../tests/requirements.txt), then run `python -m unittest discover -s tests -v` from the repository root. These checks do not establish BigQuery runtime, transaction behavior, permissions, costs, or current NOAA results.

**Run-instruction verification against an actual build: completed.** The documented sequence, actual settings, full scripts, registry transitions, curation gates, and A–E outputs were checked against this run. P2 is ready for David’s review and submission through [PR #3](https://github.com/DavidBraun777/WeatherForge-Warehouse/pull/3), left unmerged. P3 remains next work.
