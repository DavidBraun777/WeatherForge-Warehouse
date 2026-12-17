# Minnesota storm atlas

A Minnesota insurance analyst can use these counts to choose a county and a month for a preparedness exercise. **Where would a flash flood drill make sense, and would a short list hide any equally ranked counties?**

[View the map](preview.png) · [Download the standalone HTML](https://github.com/DavidBraun777/WeatherForge-Warehouse/raw/refs/heads/portfolio/warehouse-explorer/portfolio/index.html) · [Open the submitted P4 dashboard](https://davidbraun777.github.io/WeatherForge-Warehouse/)

Open the downloaded `index.html` in a browser with JavaScript enabled. If GitHub displays source code, use **Download raw file** on [the file page](index.html). The map, rankings, replay and three aggregate downloads work offline. Links to the PDF, evidence and SQL need internet access. Opening the page never starts a query.

## Try the investigation

1. **County map** opens on 2024 flash floods. Compare St. Louis (32) with Itasca (5). Click June to see how much of the annual count occurs in one month. Click June again to return to the full year.
2. **Show ties** highlights Winona. Both Winona and Fillmore have three reports. A five-row limit keeps just one because FIPS determines the display order within a tie. Switch to tornadoes for three more omitted counties. Across the four hazards, retaining all ranks through five produces 24 entries instead of 20.
3. **Data lineage** shows why the warehouse reduces 885 eligible location rows to 809 event facts. Counting every location would inflate the event total by 76, or about 9.4%. Each stage links to the SQL and retained evidence.
4. **Reliability replay** follows a controlled change to a frozen copy. Move one event outside the Minnesota filter and the June count falls from 32 to 31. St. Louis stays first. Compare the event count with rank to see what rank alone would miss. Restoration returns every monthly and annual row to baseline.

## What feeds each view

| View | Source and time | Verification |
| --- | --- | --- |
| County map and downloads in the preview | [NOAA NCEI 2024 event details](data/noaa.json), object updated November 19, 2026 | 80 represented counties, 320 county and hazard pairs, 3,840 monthly cells and 809 distinct events. The independent extract agrees with the 24 saved rankings and the June example. |
| Warehouse lineage and replay | [December 1 BigQuery capture](../evidence/p2_20261201_01/run-summary.json) and [December 2 publication and tests](../evidence/p3_20261202_01/run-summary.json) | [Independent Raw comparison](../evidence/p3_20261202_01/report-check.json) and six monthly or annual comparisons with baseline. |
| Full warehouse edition | [SQL 13](../sql/13_export_serving.sql) against published snapshot `p2_20261201_01`, pending import | Each monthly group must agree with an independent Raw count. Annual totals, ties and coverage must reconcile before the build accepts it. |

The national NOAA file contains **69,802 distinct event IDs**. BigQuery recorded **69,801** in the national capture. The difference in those counts does not identify which records changed. Agreement on Minnesota totals and the shortlist cannot establish that every monthly cell matches. The preview therefore identifies its source in the header, downloads, lineage and footer. A verified export replaces the map data as a unit. An invalid export stops the build.

**Read the map carefully.** All 87 Minnesota county outlines use [Census geography](GEOGRAPHY.md). Hatching marks counties outside the 80 represented by at least one eligible report in 2024. A zero means no report for this group within the active source. The map counts distinct event IDs for county-coded records, assigns each to its start month and includes four hazards. Month ranks are computed in the browser. Rank is one plus the number of counties with larger counts. The shortlist hides zero counts. **All 80 counties** includes them. Reports can belong to the same storm system. These counts cannot estimate severity, insured losses, exposure-adjusted risk or reporting completeness.

## Reproduce the preview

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
python -m pip install playwright==1.62.0
python -m playwright install chromium
python portfolio/smoke.py
```

## Rebuild with the warehouse results

Follow the [export instructions](SERVING.md) with an authorized account or import a saved aggregate result. The query uses the US region with a 1 GiB maximum bytes billed. Keep credentials, raw files and the original download out of Git. No visitor needs access to Google Cloud.

```sh
python portfolio/serving.py --input /path/to/sql13-results.csv
python portfolio/build.py
python portfolio/gate.py
python portfolio/smoke.py
```

This build targets the retained 2024 capture. Refreshing that export does not ingest a new year. A different capture requires a new [warehouse run](../docs/p2-build.md), evidence, checks and reviewed labels. Recreate the screenshot and update the source notes when the selected source changes.

## Validation and publication

[GitHub Actions](../.github/workflows/portfolio-validation.yml) checks feature pushes, runs the browser interactions and validates the SQL tests, report, exports and generated page. It has read-only repository permissions and no deployment step. The existing Pages site and P4 delivery remain separate.

After grading, `python portfolio/gate.py --stage /path/to/new-directory` requires the full export and a fresh directory. It runs the validation suite before copying only `index.html` and `.nojekyll`. A separate manual review and publication decision are still required. The optional manual Actions package becomes available once the workflow reaches the default branch.

**Accountability.** AI assisted with various parts of this project, including the explorer, export query and checks. The checks compare the shortlist with saved BigQuery evidence, rebuild the NOAA aggregate, exercise the SQL logic locally with temporary synthetic data, reject missing or altered input and verify browser downloads and playback. The SQL test uses a local translation. A BigQuery job record and the real 3,840-row result are still needed to verify the new export against the warehouse.
