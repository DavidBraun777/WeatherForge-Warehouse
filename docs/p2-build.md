# P2 — Working Ingestion, Curation & Acceptance Checks

**David Braun · SEIS 732 · December 1, 2026 (America/Chicago)**

**BigQuery execution: NOT RUN for this update.** The three scripts are prepared; a successful build and its observed results are still required. Complete the `NOT RUN` entries before submitting. The [October P0 evidence](../evidence/p0-feasibility-results.md) is historical profiling, not a retained P2 capture.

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
| Capture identifier | Set the same unused `v_snapshot_id` in all scripts; prepared value: `p2_20261201_01`. |
| Scope / transformation versions | `mn_2024_county_four_hazards_v1` / `wf_event_v1` |

The nine fields are `event_id`, `state_fips_code`, `cz_type`, `cz_fips_code`, `cz_name`, `event_type`, `event_begin_time`, `event_end_time`, and `location_index`. Ingestion rechecks P0's observed STRING types except for the two DATETIME fields, preserves their values in Raw, and adds `snapshot_id`, UTC `captured_at`, and `source_table`.

**One Raw row** represents one annual-source row within the capture; it may be one of several locations for an event. Ingestion reads the nine fields once, then atomically appends that set and its registry record. An empty annual capture or reused ID is rejected. Permanent setup objects may be created before the transaction; a failed transaction must not register a partial Raw capture.

### Input execution record

| Record | Observed value |
| --- | --- |
| Operator, run date/time, timezone | **NOT RUN** |
| Actual snapshot ID and `captured_at` | **NOT RUN** |
| Ingestion job ID/link, location, maximum-bytes setting | **NOT RUN** |
| Source-read estimate; actual processed/billed bytes | **NOT RUN** |
| Annual Raw rows; eligible Raw rows; eligible distinct IDs | **NOT RUN** |
| Source version/last-modified metadata, if available | **NOT RUN** |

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

Complete these quantities for the selected capture using the script summaries and acceptance result set E:

| Quantity | Observed value | Required explanation or relationship |
| --- | --- | --- |
| Annual Raw rows | **NOT RUN** | Includes all selected-field annual rows. |
| Known outside-scope / indeterminate rows | **NOT RUN** | Exclusions remain in Raw; unresolved eligibility must be zero. |
| Eligible Raw rows / invalid eligible rows | **NOT RUN** | Eligible rows include location repetitions; unresolved invalid eligible records must be zero. |
| Eligible distinct event IDs | **NOT RUN** | Independent expected fact count. |
| Curated fact rows / sum of `event_count` | **NOT RUN** | Both equal the eligible distinct-ID count. |
| Sum of `source_row_count` | **NOT RUN** | Equals eligible Raw rows. |
| Event rows after dimension joins | **NOT RUN** | Equals fact rows; joins preserve one row per event. |

Explain material differences at the correct grain. Annual Raw and Curated row counts need not match. County coverage remains the source-represented set, not a claimed complete statewide reference.

| Trace stage | Actual field or rule | Evidence/status |
| --- | --- | --- |
| Source → Raw | `storms_2024.event_id` → unchanged `storms_2024_capture.event_id` for the selected snapshot. | Schema/capture verification **NOT RUN**. |
| Raw → Curated | `NULLIF(TRIM(event_id), '')`; validate assignments, then produce one fact per snapshot/ID with `event_count = 1`. | Result set E's distinct-ID, fact, event-measure, and supporting-row counts: **NOT RUN**. |
| Audience measure | Sum event contributions by county and hazard; add month for the supporting question. | Acceptance supplies an explicit-capture preview. Formal Serving and published rankings remain **planned for P3**. |

## 3. Run and interpret two acceptance checks

Run [sql/04_acceptance.sql](../sql/04_acceptance.sql) after curation using the same ID. It inspects implemented Curated objects and independently derives expected membership and grouped counts from retained Raw.

| Risk and affected result | Check code | Expected result and why | Observed result | Interpretation/action |
| --- | --- | --- | --- | --- |
| Duplicate events, lost dimension matches, or join multiplication distort counts. | **C1 — Curated grain and relationships** | Zero invalid/duplicate fact keys, missing/multiple dimension matches, or inconsistent capture metadata; one unit contribution per event after joins. | **NOT RUN** | Investigate violations, fix or justify their treatment, and record the post-action result. |
| Events or assignments change between Raw and Curated, misstating county activity. | **C2 — Independent Raw-to-Curated reconciliation** | Zero unexplained event-membership/assignment or county/hazard/month differences; supporting counts reconcile. Equal grand totals alone cannot detect county misassignment. | **NOT RUN** | Record expected/observed totals and mismatch counts, explain differences, then rerun after any correction. |

C1/C2 above label the script's two checks, not the course's cumulative rubric criteria.

| Result set | What to save or inspect |
| --- | --- |
| **A — outcomes** | Save both rows: expected violations, observed violations, PASS/FAIL. |
| **B — diagnostics** | Inspect metric-level violations explaining either outcome. |
| **C — grouped differences** | Inspect county/hazard/month mismatches. Assertions then stop a failed script before D/E. |
| **D — ranking preview** | After passing checks, inspect ranks up to 5 per hazard, including ties. It selects one explicit capture; it is not published Serving. Save a compact example. |
| **E — counts/trace** | Save `raw_annual_rows`, `excluded_scope_rows`, `indeterminate_rows`, `eligible_raw_rows`, `eligible_distinct_event_ids`, `curated_event_rows`, `joined_event_rows`, `curated_event_measure`, `traced_source_row_count`, repeated-ID/additional-occurrence counts, represented county/hazard/month counts, and `c1_violations`/`c2_violations`. |

**Acceptance execution record:** operator/date/time, snapshot ID, parent job ID/link, relevant child-job IDs, location, processed/billed bytes, and final outcomes: **NOT RUN**. In BigQuery Studio, open the child-statement results when only the final result is displayed. Use A/E to complete the evidence tables and explain what the results establish. A completed query job or `curated_ready` status alone is not acceptance evidence.

## 4. Make the run reproducible and record the next step

### Ordered execution

The operator needs authorized source reads, job execution in `seis-732-david`, and destination object creation/use permissions. Use **GoogleSQL**, location **US**, and **session mode/Create session disabled**. Run each file as one complete script. Permanent DDL is outside transactions; unhandled transaction errors roll back the transaction. Google's [multi-statement-query](https://docs.cloud.google.com/bigquery/docs/multi-statement-queries) and [transaction](https://docs.cloud.google.com/bigquery/docs/transactions) guidance describe these behaviors.

1. **Check source and cost settings.** Confirm schema using the source-schema query in [00_feasibility.sql](../sql/00_feasibility.sql). Separately inspect/dry-run the `SELECT` marked **SOURCE SELECT** in [02_ingest.sql](../sql/02_ingest.sql). Set Maximum bytes billed to **1,073,741,824**, or the lower course limit, in the actual client; a comment does not set it. Stop if the estimate exceeds the limit. A script dry run stops at the first DDL and does not validate the whole script.
2. **Choose one capture ID.** Inspect existing registry/Raw objects if present. Set the same unused `v_snapshot_id` in all three scripts. Use one operator; do not run the same capture concurrently.
3. **Run [02_ingest.sql](../sql/02_ingest.sql).** It creates missing setup objects and atomically appends Raw plus registry metadata, rejecting reused IDs. Save the capture metadata, counts, and job details in section 1. If suitable Raw already exists, document and reuse that capture instead of recreating it solely for evidence.
4. **Run [03_curate.sql](../sql/03_curate.sql).** Save its `build_gates` child result, final summary, and job details. Resolve failed gates without discarding evidence. It refuses existing facts or a completed capture. Retry only when status remains `raw_ready` and no facts exist; document the reason and any versioned code correction.
5. **Run [04_acceptance.sql](../sql/04_acceptance.sql).** Save and interpret A–E as applicable in sections 2–3. This reads persistent Raw/Curated objects and creates only temporary work tables. Repeating acceptance is not the formal full-pipeline same-input rerun required by P3.
6. **Verify instructions and submit.** Compare this guide with the actual run; replace `NOT RUN`, explain exceptions, and record the code commit used. Commit code and observed evidence. Submit the repository URL and evidence commit link/short ID in Canvas, identifying `docs/p2-build.md`.

### Changes, retention, and next step

Ingestion appends a new complete capture; curation inserts/updates shared dimensions, appends its facts, and updates readiness. County labels follow Type 1 spelling policy, so historical spelling is not promised. No P2 script replaces earlier captures or marks a capture published. Retain Raw, registry metadata, and earlier facts. Save compact aggregates and relevant job references before transient query results expire; keep source extracts and credentials out of Git.

A new source extraction receives a new capture ID. Preserve the reason and treatment for any failure or code correction; a fresh extraction is not the same retained input. The December 1 preparation environment had no available BigQuery execution connection, so the cloud run and verification below remain outstanding.

**Current limitation:** no observed P2 BigQuery build has been recorded. Local review cannot replace successful execution and interpreted results. The continuing data limitation is that one year's reported events and source-represented counties do not establish complete reporting, insured risk, or a validated geographic reference.

**Next concrete P3 step:** build the county/hazard/month Serving output for an explicitly selected validated capture and reconcile it to these facts. Add publication, formal same-input rerun, changed-input/correction/history demonstrations, and completed lineage evidence. Aggregate captures separately; never mix latest rows per event or sum event contributions across captures.

**AI/tool accountability:** ChatGPT prepared SQL and documentation from this project's P0/P1 evidence/model, Chandler's supplied feedback, and the P2 brief. Project-specific decisions preserve location rows in Raw, validate event assignments, retain complete captures, and independently check the county-event measure. David remains responsible for understanding and reviewing these choices. Record the actual execution operator and verification. Identify local syntax/synthetic checks separately; they are not NOAA observations or P3 history results.

**Local verification, December 1:** all three scripts parsed in the BigQuery dialect without fallback commands. The [12 local tests](../tests/test_p2_sql_logic.py) passed using SQLGlot 30.36.0 and DuckDB 2.0.1. They execute the actual curation and acceptance SQL after dialect/scripting adaptation against synthetic records. Cases cover repeated locations, unresolved eligibility, conflicting annual assignments/labels, invalid dates/provenance, capture overwrite refusal, dimension fanout/missing matches, incorrect source-row trace, and a county-assignment swap that preserves aggregate totals. Install [tests/requirements.txt](../tests/requirements.txt), then run `python -m unittest discover -s tests -v` from the repository root. These checks do not establish BigQuery runtime, transaction behavior, permissions, costs, or current NOAA results.

**Run-instruction verification against an actual build: NOT RUN.** Complete only after executing in the authorized course project and comparing observed results with the expectations above.
