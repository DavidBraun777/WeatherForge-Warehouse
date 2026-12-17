# Minnesota storm atlas

**Where should a Minnesota insurance team hold a flash flood drill?** Follow one day of reports, test a different way of counting them, then check how the underlying warehouse behaves when records change.

[Investigation preview](preview.png) · [Map preview](atlas.png) · [Systems comparison](systems.png) · [Download the standalone HTML](https://github.com/DavidBraun777/WeatherForge-Warehouse/raw/refs/heads/portfolio/warehouse-explorer/portfolio/index.html) · [Original P4 dashboard](https://davidbraun777.github.io/WeatherForge-Warehouse/)

Open the downloaded `index.html` with JavaScript enabled. Use **Download raw file** on [the file page](index.html) if GitHub shows code. The five views and six data downloads work offline. Links to GitHub and the PDF require internet access. The rotating globe and satellite are illustrations. **Pause motion** stops the animation. A reduced-motion preference starts it paused.

## Try the investigation

1. **Investigation** starts near Chisholm. Play the timeline, pick a location or choose a report from the list. Select **Episodes** to regroup the flash floods. St. Louis moves from first to a tie for fourth. [Inspect the event keys and time conventions](EPISODE.md).
2. **County map** opens on 2024 flash floods. Compare St. Louis (32) with Itasca (5). Click June, then click it again for the full year. Play the months or export either [Parquet table](PARQUET.md), the manifest, annual and monthly CSVs or the complete aggregate JSON.
3. **Show ties** highlights Winona. Both Winona and Fillmore have three reports. A five-row limit keeps just one because FIPS determines the display order within a tie. Switch to tornadoes for three more omitted counties. Retaining every rank through five gives 24 entries across all hazards.
4. **Lineage** explains why 885 eligible location rows yield 809 event facts. **Replay** follows a controlled change to a frozen copy. Move one event outside Minnesota and the June count falls from 32 to 31 while St. Louis stays first. Restoration brings every monthly and annual row back to baseline.
5. **Systems** compares four engineering scenarios. The [case study](PLATFORM.md) explains the design decisions and failure modes. For an interactive sensitivity test, run the [local Shiny workbench](workbench/README.md) and exclude June.

## What feeds each view

| View | Source and time | Verification |
| --- | --- | --- |
| Flood investigation | [WeatherForge Parquet and NOAA episode details](EPISODE.md) | 809 event keys agree across the two detail files. All 32 St. Louis reports match on event text, coordinates and timestamps. The 2024 statewide scope has 85 episodes across four hazards. |
| Shiny workbench | [Typed Parquet exports and manifest](PARQUET.md) | All 48 county ranking scenarios are checked against sums of the other eleven months. |
| County map and downloads | [SQL 13](../sql/13_export_serving.sql) read the published BigQuery snapshot `p2_20261201_01` on December 17, 2026. [Saved aggregate](data/serving.json) | All 3,840 monthly counts match independent counts from retained Raw rows. Each of the 320 annual totals and ranks reconciles. |
| Warehouse lineage and replay | [December 1 capture](../evidence/p2_20261201_01/run-summary.json) and [December 2 publication and tests](../evidence/p3_20261202_01/run-summary.json) | [Independent Raw comparison](../evidence/p3_20261202_01/report-check.json) and six monthly or annual comparisons with baseline. |
| Independent build check | [NOAA NCEI 2024 event details aggregate](data/noaa.json), source updated November 19, 2026 | Every Minnesota county, hazard, monthly count, annual count and rank matched the BigQuery export. |

**Why compare every month?** The national NOAA file contains 69,802 distinct event IDs. BigQuery recorded 69,801. Matching totals can conceal a report assigned to a different month. The build compares every group across the two sources and stops if a single value changes. Agreement applies to these Minnesota aggregates. It cannot establish that the two files contain identical individual events.

**Read the map carefully.** All 87 Minnesota county outlines use [Census geography](GEOGRAPHY.md). Hatching marks counties outside the 80 represented by at least one eligible report in 2024. A zero means no report for this group within the active source. The map counts distinct event IDs for county-coded records, assigns each to its start month and includes four hazards. Month ranks are computed in the browser. Rank is one plus the number of counties with larger counts. The shortlist hides zero counts. **All 80 counties** includes them. Reports can belong to the same storm system. These counts cannot estimate severity, insured losses, exposure-adjusted risk or reporting completeness.

## Reproduce the atlas

Run from the repository root with Python 3.12 and Node.js 24. The checked-in HTML includes all required data, styles, map geometry and JavaScript.

```sh
python -m pip install -r tests/requirements.txt -r product/p4-requirements.txt
python portfolio/build.py
python portfolio/gate.py
```

To rebuild the independent reference, obtain the [public Parquet object](https://storage.googleapis.com/noaa-ncei-ipg/notebooks/data/stormevents/storm_events_database_details/YEAR=2024/data.parquet?generation=1795131831140383) outside the repository. [noaa.py](noaa.py) checks its exact SHA-256 before aggregating. The generation may become unavailable if NOAA replaces the object. The saved aggregate still supports an offline rebuild.

```sh
python portfolio/noaa.py /path/to/2024.parquet --output /tmp/atlas-check.json
cmp /tmp/atlas-check.json portfolio/data/noaa.json
```

For the browser checks, run

```sh
python -m pip install playwright==1.62.0 -r portfolio/workbench/requirements.txt
python -m playwright install chromium
python portfolio/smoke.py
python portfolio/workbench/smoke_workbench.py
```

For a full rebuild of the event comparison, use the [two pinned source files and verification command](EPISODE.md). Offline validation checks the saved case digest. It does not retrieve a new NOAA file or query BigQuery.

## Refresh the warehouse export

Follow the [export instructions](SERVING.md) with an authorized account or import a saved aggregate result. The query uses the US region with a 1 GiB maximum bytes billed. Keep credentials, raw files and the original download out of Git. No visitor needs access to Google Cloud.

```sh
python portfolio/serving.py --input /path/to/sql13-results.csv
python portfolio/parquet_exports.py
python portfolio/episode.py --check
python portfolio/build.py
python portfolio/gate.py
python portfolio/smoke.py
```

This build targets the retained 2024 capture. Refreshing that export does not ingest a new year. A different capture requires a new [warehouse run](../docs/p2-build.md), evidence, checks and reviewed labels. Recreate the screenshot and update the source notes when the selected source changes.

## Validation and publication

[GitHub Actions](../.github/workflows/portfolio-validation.yml) checks feature pushes, runs the browser interactions and validates the SQL tests, report, exports and generated page. It has read-only repository permissions and no deployment step. The existing Pages site and P4 delivery remain separate. [Security checks](SECURITY.md) block unexpected outbound connections in the atlas, detect common credential formats and verify the release directory.

After grading, `python portfolio/gate.py --stage /path/to/new-directory` requires the full export and a fresh directory. It runs the validation suite before copying only `index.html` and `.nojekyll`. A separate manual review and publication decision are still required. The optional manual Actions package becomes available once the workflow reaches the default branch.

**Accountability.** AI assisted with various parts of this project, including the explorer, export query and checks. [Two read-only BigQuery jobs](SERVING.md) returned the published results and a compact transfer of the same aggregates. The importer checked the independent Raw count for each month. The build matched the NOAA reference, the 24 saved rankings and the June replay example. A test moved one report between months while preserving annual ranks and totals. The comparison rejected that change. The event summaries paraphrase NOAA narratives. The [reconciliation script](episode.py) checks underlying event text, coordinates, dates and times against both detail sources. Browser checks covered all 32 reports, hazard and month combinations, downloads, ranking-unit changes and playback. The [workbench tests](workbench/smoke_workbench.py) independently recompute the 3,840 scenario ranks and check that foreign origins are rejected.
