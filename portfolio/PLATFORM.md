# WeatherForge · Two systems for one weather question

**David Braun · Systems and platform engineering**

A Minnesota analyst needs to choose a county for a flash flood preparedness exercise. St. Louis County looks like the obvious answer. The annual report shows 32 events there and five in the next county. The choice gets more interesting when the analyst asks how often flooding *recurred*.

All 32 St. Louis reports started on June 18, 2024. NOAA grouped them into one episode. For a drill about handling a surge of reports, St. Louis is an excellent case. For separate episodes across the year, Marshall, Polk and Winona each had two.

[Original WeatherForge](https://github.com/DavidBraun777/WeatherForge/tree/935018f4c8c96c362072b0f8f8cb339cb60b3aaf) · [WeatherForge Warehouse](https://github.com/DavidBraun777/WeatherForge-Warehouse/tree/portfolio/warehouse-explorer) · [Investigation and source checks](https://github.com/DavidBraun777/WeatherForge-Warehouse/blob/portfolio/warehouse-explorer/portfolio/EPISODE.md)

![The Minnesota investigation opens with the first of 32 reports, near Chisholm.](https://raw.githubusercontent.com/DavidBraun777/WeatherForge-Warehouse/refs/heads/portfolio/warehouse-explorer/portfolio/preview.png)

## Why build two systems?

The original team needed to explore decades of events, geography and weather observations on a local machine. I needed the warehouse to answer a narrower question repeatedly and explain why each number changed. Both start with NOAA reports. Each takes its own path from source to product.

```mermaid
flowchart TB
    S["NOAA Storm Events"] --> L["Minnesota data lake"]
    S --> W["BigQuery warehouse"]
    G["GHCN daily observations"] --> L
    L --> P["Event and weather Parquet"]
    W --> F["Event facts by capture"]
    P --> D["Historical Shiny dashboard"]
    F --> R["Published counts and ranks"]
    P -->|2024 event records| C["Reconcile both paths"]
    N["NOAA detail with episode IDs"] --> C
    R -->|Monthly and annual results| C
    C --> A["Offline atlas and flood investigation"]
    R --> Q["Verified Parquet exports"]
    Q --> B["Local Shiny workbench"]
    classDef lake fill:#e5efff,stroke:#3264a1,color:#102f3a
    classDef warehouse fill:#dcf2e9,stroke:#08736e,color:#102f3a
    classDef check fill:#fff0dc,stroke:#b35e20,color:#532b13
    class L,P,D lake
    class W,F,R,Q,B warehouse
    class C,A check
```

## Choose by the decision

| Scenario | Choose | Benefit | Cost or limit |
| --- | --- | --- | --- |
| Study storms across 1950–2025 or read individual narratives | Original lake and Shiny dashboard | Flexible event detail and weather context in local files | Historical coverage varies. A daily statewide weather average cannot establish local conditions. |
| Publish a repeatable 2024 county ranking | BigQuery warehouse | Explicit event grain, fixed capture, independent checks and tie rules | Maintaining dimensions and publication checks takes work. A new field may require a fresh capture. |
| Explain the difference between events and episodes | Both paths plus NOAA details | Trace individual reports and compare an alternative measure with the published one | Event identifiers must match across files. A NOAA episode is an administrative grouping, with no guarantee of a single physical storm. |
| Share with a public audience | Standalone HTML atlas | Readers need no account, server or query budget | A maintainer must rebuild the snapshot to show corrections. Every embedded value is public. |
| Stress-test the result without changing production | Local Python Shiny and DuckDB | Analysts can omit one month and recompute any county comparison | Requires a local Python installation. The exercise simulates missing data. |

## How I checked the handoff

**Define the unit before joining.** The warehouse retained 85,896 annual source rows. Filtering to four hazards and county reports in Minnesota left 885 rows. Repeated locations accounted for 76 extra rows. Counting one event per capture reduced the total to 809, with the source-row counts still available for reconciliation.

**Compare the smallest shared unit.** The reconciliation script applied the same year, geography and hazard filters to the original 55,384-row Parquet file. The lake and the NOAA details matched on all 809 event keys. The public warehouse export contains aggregates. The check covered all 80 counties × four hazards × twelve months, including 3,531 zeroes. All 3,840 counts and 320 annual totals and ranks matched. Both paths depend on NOAA, so the check establishes consistency of processing. It cannot establish complete reporting.

**Try to break the conclusion.** Changing one state code in a frozen copy drops St. Louis from 32 to 31 and leaves it in first place. Restoring the input recovers every output row. Omitting June in a separate Shiny scenario leaves only nine of 76 Minnesota flash flood reports. The county leaders change. The experiments answer different questions about pipeline behavior and the sensitivity of the decision.

**Keep query authority private.** The maintainer exports a published capture and compares it with the retained input. The release process checks file digests, schemas, reference counts and browser behavior. Visitors receive a self-contained file with no cloud credentials. The workbench reads the same snapshot from two typed Parquet tables and listens on the local machine only.

## What the comparison changed

The original question asked for a ranked county list. The investigation makes the unit of comparison visible. Switching from event IDs to episode IDs moves St. Louis from first to a tie for fourth. A user planning a drill can now choose a location based on the skill the team needs to practice.

A next step would be to preserve episode identifiers in a new warehouse capture and validate their relationship to events. The existing snapshot should stay reproducible. County episode counts cannot simply be added because a single episode may cross county lines.

[Warehouse SQL](https://github.com/DavidBraun777/WeatherForge-Warehouse/tree/portfolio/warehouse-explorer/sql) · [Reliability evidence](https://github.com/DavidBraun777/WeatherForge-Warehouse/blob/portfolio/warehouse-explorer/evidence/p3_20261202_01/run-summary.json) · [Analyst workbench](https://github.com/DavidBraun777/WeatherForge-Warehouse/tree/portfolio/warehouse-explorer/portfolio/workbench) · [Access and cost controls](https://github.com/DavidBraun777/WeatherForge-Warehouse/blob/portfolio/warehouse-explorer/portfolio/SECURITY.md)

**Credits.** David Braun, Odin Lee and Jannah ElNemr collaborated on the original WeatherForge project. David Braun developed WeatherForge Warehouse as a separate project. NOAA/NCEI supplies the storm and weather records. County outlines come from the U.S. Census Bureau via us-atlas. AI assisted with implementation, documentation and test design. The [verification guide](https://github.com/DavidBraun777/WeatherForge-Warehouse/blob/portfolio/warehouse-explorer/portfolio/README.md) describes the checks and their limits.
