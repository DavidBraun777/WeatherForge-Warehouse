# One day in St. Louis County

**Which county should host a flash flood exercise?** The answer changes with the skill being tested. For a drill about handling many reports from the same episode, choose St. Louis County. For repeated episodes in one county, compare Marshall, Polk and Winona.

| Question about 2024 Minnesota flash floods | Measure per county | Finding |
| --- | --- | --- |
| Where did the most events appear? | Distinct event IDs | St. Louis leads with 32. Itasca follows with five. |
| Where did the most different episodes appear? | Distinct episode IDs | Marshall, Polk and Winona tie for first with two each. St. Louis ties for fourth with one. |

Across Minnesota, 76 flash flood events belong to **16 distinct NOAA episodes**. Summing county-level episode counts gives 29 because an episode can cross county lines. Count distinct IDs again at the statewide level. Neither measure establishes reporting completeness, future probability or insured losses.

## Trace a report

In the [case data](data/episode.json), event **1196188** begins near Chisholm at **13:32** on June 18. Its St. Louis County code is 27137. It contributes one event to the June count and one to the annual count. Event **1196193** begins near Side Lake at 14:00. Together these count as two events and one episode, **193537**.

All 32 St. Louis flash flood events that year started on June 18 between 13:32 and 20:02. Fifteen have an end date of June 19. The six-hour, thirty-minute span measures the distance between first and last starts. It does not measure flood duration. The display preserves NOAA's recorded date, clock and `CST-6` label without daylight-saving or browser conversions.

Episode 193537 accounts for 44 flash flood reports across Minnesota, including those 32, and 52 reports across the four selected hazards. This is a reporting group. [NOAA's field definitions](https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/Storm-Data-Bulk-csv-Format.pdf) allow several events in an episode. These data cannot establish how many separate physical storm systems occurred.

## Why both projects matter

| Input | Contribution | Check |
| --- | --- | --- |
| [Original WeatherForge Parquet](https://github.com/DavidBraun777/WeatherForge/blob/935018f4c8c96c362072b0f8f8cb339cb60b3aaf/data/storm_events_mn.parquet) | Minnesota event IDs, dates, locations and event text across 1950–2025 | Filter 55,384 rows to the warehouse scope. Verify IDs and monthly counts. |
| [NOAA NCEI 2024 event details](https://storage.googleapis.com/noaa-ncei-ipg/notebooks/data/stormevents/storm_events_database_details/YEAR=2024/data.parquet?generation=1795131831140383) | Episode IDs, report sources, time labels and location descriptions | Match all 809 event keys to the original Parquet. For the 32, require matching event text, start and end times and start coordinates. |
| [BigQuery export](data/serving.json) | Published county and hazard counts, monthly groups and annual ranks | Rebuild every group from the matched detail files and compare against all 3,840 monthly counts and 320 annual totals and ranks. |

[The pipeline](episode.py) restricts both detail files to Minnesota county-coded events beginning in 2024 in the four warehouse hazards. It compares the full set of event ID, county FIPS, normalized hazard and start month combinations. The resulting 809 events span 85 NOAA episodes. Only **after** selecting all St. Louis flash flood records for the year does it test whether they share an episode and start date.

The warehouse independently validates counts against [retained Raw data](SERVING.md). Its public aggregate export contains neither event IDs nor episode IDs. The case comparison to BigQuery is therefore at the aggregate level. Both projects use NOAA data, so agreement tests consistency of the transformations.

**Map limits.** The 32 reports have 30 distinct start coordinates. Two pairs share points. Use the selector to reach overlapping reports. Points approximate where the events began. They do not delineate flooded areas, a storm's path or affected properties. Location labels use NOAA's reference place, distance in miles and direction when the recorded offset is positive. Short summaries are editorial paraphrases of the event narratives. They play no role in the calculations.

## Reproduce the case

From the repository root, the offline check verifies the pinned case digest and its link to the validated warehouse export.

```sh
python portfolio/episode.py --check
python -m unittest discover -s portfolio -p test_episode.py -v
```

For a complete rebuild, download both public inputs linked above outside this repository. The original lake file comes from the pinned revision. The NOAA object generation may become unavailable if the provider removes that version. The script checks both SHA-256 values before reading the Parquet files.

```sh
python -m pip install -r tests/requirements.txt
python portfolio/episode.py --lake /path/to/storm_events_mn.parquet --noaa /path/to/2024.parquet --check
```

Omit `--check` with both inputs to regenerate the verified JSON. The offline check alone does not repeat the source joins. For a new capture, review the data scope, input hashes, summaries keyed by event ID, time labels and findings before pinning a new case digest.
