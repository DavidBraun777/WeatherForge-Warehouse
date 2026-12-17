# Minnesota storm reports for 2024

[**Explore the dashboard**](https://davidbraun777.github.io/WeatherForge-Warehouse/) · [Report (PDF)](report/WeatherForge_Historical_Report.pdf) · [CSV](report/leading_counties.csv) · [JSON](report/leading_counties.json) · [Source and file checksums](report/provenance.json)

For a Minnesota insurance analyst planning a flash flood exercise, **start with St. Louis County in June**. The 2024 ranking shows 32 reported events there, compared with 5 in Itasca. The frozen replay puts all 32 in June. Before choosing a scenario, check whether several reports describe the same weather system.

## How to use the report

- **Read or print** the two-page PDF. Page 1 compares counties within four hazards. Page 2 shows how the shortlist changes under a five-row limit and how to verify the June result. GitHub's **Download raw file** works if the preview fails.
- **Explore by hazard** on [GitHub Pages](https://davidbraun777.github.io/WeatherForge-Warehouse/). Select **Flash flood**, then **Highlight rows a five-county limit would drop**. Try **Tornado** next. The PDF and CSV links always include all four hazards.
- **Work offline** by downloading the repository ZIP from **Code → Download ZIP** and extracting it. Open [product/report/index.html](report/index.html) locally. Keep the report folder together for the PDF and CSV links.
- **Compare printed counts** across panels. Each panel scales its bars to its own highest count. The headline 809 covers the full selection of events, including counties below the cutoff. A hazard filter changes the visible rows only.

All formats use public aggregates. No app server, Python installation or Google account is needed to read them. The HTML tables also work without JavaScript. The product gives readers no access to the underlying private warehouse. No change to BigQuery permissions is required for this delivery.

## Why the shortlist has 24 rows

An analyst needs to see when the data give two counties equal priority. A fixed five-row layout saves space, but a county's numeric code can then decide which cases get considered. The comparison below uses the [published rows](../evidence/p3_20261202_01/run-summary.json), sorted by descending count and then ascending county FIPS. The report uses SQL `RANK()` on **count alone** within each capture, year and hazard. Equal counts share rank and the next position skips accordingly.

| Hazard | First five rows | Ranks ≤ 5 | Cases hidden by the five-row limit |
| --- | ---: | ---: | --- |
| Flash flood | 5 | 6 | Winona, with 3 events, tied with Fillmore for fifth |
| Hail | 5 | 5 | None |
| Thunderstorm wind | 5 | 5 | None |
| Tornado | 5 | 8 | Mower, St. Louis and Waseca, each with 2 events, tied for second |
| **Total** | **20** | **24** | **4 county and hazard pairs** |

The extra four rows fit on the first PDF page. The [build](build_report.py) calculates the omissions, checks the HTML highlights and reads back the ranks, names and counts from the PDF. All 24 entries also match the [earlier Curated result D](../evidence/p2_20261201_01/acceptance-D-rankings.json), which aggregates joined facts directly. This tests the effect of the display rule. No insurer usability study or loss prediction was performed.

## Trace the 32 flash floods

1. **Raw.** [Ingestion](../sql/02_ingest.sql) saved nine fields from `bigquery-public-data.noaa_historic_severe_storms.storms_2024` in `seis-732-david.wf_raw.storms_2024_capture`. The [December 1 capture](../evidence/p2_20261201_01/run-summary.json) has 85,896 annual rows. Minnesota state code 27, county type C, and flash flood, hail, thunderstorm wind or tornado leave 885 rows.
2. **Curated.** [Curation](../sql/03_curate.sql) checks event assignments and groups eligible occurrences by trimmed event ID within one snapshot. The fact key is `(snapshot_id, event_id)`. Each fact adds one event and preserves its supporting row count separately. The [acceptance results](../evidence/p2_20261201_01/run-summary.json) show 39 repeated IDs and 809 facts after joining the county, hazard, date and snapshot dimensions. Counting source rows would add 76, or **9.4%** relative to 809.
3. **Serving.** [Monthly SQL and annual rank](../sql/05_serving.sql) group by capture, county, hazard and start month using the source `event_begin_time` DATETIME. The grid has 80 represented counties × 4 hazards × 12 months = 3,840 rows. The annual view sums 12 months per group, then ranks all counties within each hazard. [Export SQL](../sql/11_evidence.sql) keeps ranks through fifth. Find `27137` and `flash flood` in [leading_counties.csv](report/leading_counties.csv) for the **annual 32, rank 1**.
4. **June evidence.** In the [saved BigQuery summary](../evidence/p3_20261202_01/run-summary.json), `replay_input.retained_snapshot_id` identifies the frozen source. The `test_target` entry specifies 27137, flash flood and month 6. In `phases`, the baseline has **32 selected monthly events and 32 annual events**. The saved public export contains this replay detail and the annual shortlist. It does not include all production month rows.

| Isolated replay | June events | Annual events | Annual rank | Statewide events |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 32 | 32 | 1 | 809 |
| Same input | 32 | 32 | 1 | 809 |
| One event moved outside Minnesota, state 27 → 55 | 31 | 31 | 1 | 808 |
| Original input restored | 32 | 32 | 1 | 809 |

Rank alone hides the change, so the report shows both rank and count. The test changed one monthly group in an isolated copy. It did not change production or establish that NOAA issued a correction.

**Optional warehouse check.** [12_p4_trace.sql](../sql/12_p4_trace.sql) selects the retained published capture and compares June Raw distinct IDs, Curated contributions and Serving counts with the annual total and rank. It requires a BigQuery job in the US region and read access to the selected Raw, Curated and Serving objects. Use the existing 1 GiB maximum bytes billed per job. The query was [tested locally with synthetic data](../tests/test_p4_trace.py). The observations above come from the December BigQuery jobs. The P4 build makes no cloud calls.

## Reproduce this edition

The source was captured **December 1, 2026 at 22:24 UTC** and [verified, published and exported December 2](../evidence/p3_20261202_01/job-metadata.json). The report uses the [P3 evidence revision](https://github.com/DavidBraun777/WeatherForge-Warehouse/commit/cd72ad1cd04cb98010ce9962d588582198bdabf4) and snapshot `p2_20261201_01`. Opening it leaves that snapshot unchanged.

From the repository root, use Python 3.12 in a virtual environment. The first check reads the committed files without rewriting them. The build stages and validates replacements before copying them into `product/report/`.

```bash
python -m pip install -r product/p4-requirements.txt
python product/build_report.py --check
python product/build_report.py
python -m unittest discover -s product -v
python product/build_report.py --check
```

To test the pipeline and optional drill-down with synthetic rows, run `python -m pip install -r tests/requirements.txt` and `python -m unittest discover -s tests -v`. These tests use DuckDB and SQLGlot. The [recorded BigQuery check](../evidence/p3_20261202_01/report-check.json) independently counts distinct IDs from Raw and found **zero** monthly differences, annual count or rank differences, and duplicate keys. See [06_serving_check.sql](../sql/06_serving_check.sql) and the [lineage totals](../evidence/p3_20261202_01/lineage-trace.json).

## Refresh and limitations

The maintainer refreshes this historical report when a newer NOAA capture is needed. There is no automatic refresh. Later corrections are absent from this edition.

1. Preserve the old capture and evidence. Follow the [warehouse run order](../docs/p2-build.md#ordered-execution) with one unused ID across SQL 02–06. Check source schema, scope, event assignments, joins, totals and every group before publishing.
2. Update capture references in the [replay generator](../scripts/build_p3_reliability.py) and export SQL. Use fresh isolated replay resources and follow the [reliability and publication procedure](../docs/p2-build.md#frozen-input-and-reproducible-replay). Avoid running the original stateful scripts against completed evidence. Publish only a passing capture and confirm the current views select it.
3. Export the new Curated result D, P2 summary, P3 summary, check and lineage into new evidence directories. Update the source paths, pinned revision, dates, assertions, case study, PDF and HTML text together. Rebuild and run the checks above. Compare the displayed rows to the new export, inspect the links and verify the reader can open the product. Never sum across captures.

A zero in the monthly grid means no eligible report in the capture. An absent county in the shortlist may simply be below the cutoff. The 80 represented counties reflect source coverage. Reporting completeness and differences in exposure remain unknown. Estimating insured losses would require severity, property exposure and claims data. A useful next release would export all validated monthly groups and add storm-system identifiers for scenario review.

## GitHub Pages delivery

The [public dashboard](https://davidbraun777.github.io/WeatherForge-Warehouse/) serves the same HTML, PDF, CSV, JSON and provenance files as [the committed report](report/). A reader can now go straight to the filters without downloading a ZIP. The [initial deployment](https://github.com/DavidBraun777/WeatherForge-Warehouse/actions/runs/50164289860) used the [verified report files](https://github.com/DavidBraun777/WeatherForge-Warehouse/tree/3a784878a1bbe2be01bf45f12850abdd918048a8/product/report). A public browser check confirmed all 24 rows, the four hazard filters, the four highlighted omissions, the PDF and the CSV download.

GitHub Pages publishes the root of the dedicated `gh-pages` branch. Changes to `master` alone do not update the live site. To release a checked refresh, copy just the five files from `product/report/` to the root of `gh-pages`, keep the empty `.nojekyll` file, and commit and push that branch. Confirm the Pages deployment succeeds, then repeat the browser checks against the new export. Never put Raw data or credentials in the publishing branch.

## Accountability

AI assisted with the SQL, documentation, report generation and validation code. Codex ran the earlier BigQuery jobs through an authorized session as described in the [build record](../docs/p2-build.md). P4 reused those saved results. The checks compare Raw to Serving, compare Curated rankings to the annual export, and read back every delivered ranking from PDF, HTML, CSV and JSON. The isolated change and restoration also test what the counts should do when one event leaves scope. David Braun is responsible for the interpretation and the decision to use these reports for a preparedness exercise.
