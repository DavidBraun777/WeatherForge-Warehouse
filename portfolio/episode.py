"""Reconcile the two public detail extracts against the published warehouse grid."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

if __package__:
    from . import noaa, serving
else:
    import noaa
    import serving

OUTPUT = Path(__file__).resolve().parent / "data/episode.json"
LAKE_REVISION = "935018f4c8c96c362072b0f8f8cb339cb60b3aaf"
LAKE_SHA = "701338aff0b8f1a656dbb521768f15c984a9354c472139258469cb0043f7e152"
CASE_SHA = "133c6c050bd74d3140f491e1b238bc17139dae48145fbb37169b262bb26866dd"
FIPS = "27137"
HAZARD = "flash flood"

# Short editorial paraphrases of the pinned event narratives, keyed by NOAA event ID.
# These are display text only. They never assign a hazard, location or episode.
DETAILS = {
    1196188: "Water pooled rapidly on streets, in parking lots and in yards.",
    1196193: "Video showed 3 to 6 inches of moving water across County Road 766.",
    1196195: "A photo showed at least 6 inches of water over County Road 949.",
    1196199: "A photo showed 3 to 6 inches of water covering County Road 77.",
    1196203: "Flooding made Nelson and Big Rock roads impassable.",
    1196205: "Water rose from drains and closed a junction on Pattison Street.",
    1196208: "Water covered and eroded the junction of Vermilion Drive and County Road 115.",
    1196216: "Water crossed Highways 1 and 22. Only one lane remained open at one point.",
    1196220: "Water covered streets and yards, reaching 6 to 12 inches on some roads.",
    1196221: "Water washed out Olson Road and flooded a nearby golf course.",
    1196245: "At least 6 inches of water covered roads in the area.",
    1196246: "Video showed water at least a foot deep across streets.",
    1196247: "Water covered streets from curb to curb across Chisholm.",
    1196248: "Video showed at least a foot of water on Business Highway 169.",
    1196260: "Flooding closed US Highway 53 at Hannula Road.",
    1196296: "Photos showed a foot of water across East Pattison Street.",
    1196299: "About 6 inches of moving water crossed a gravel road.",
    1196302: "Water closed Highway 1 between Brown Road and County Road 361.",
    1196303: "Flooding closed both directions of Highway 1 between Sassas and Brown roads.",
    1196306: "Water closed Highway 73 between Forest Road 272 and Osborn Road.",
    1196308: "Video showed a washout at least 8 feet across on Breezy Point Road.",
    1196545: "Water closed sections of Highways 37 and 169 near a roundabout.",
    1196547: "Flooding closed Highway 135 between Highway 37 and Heritage Trail.",
    1196550: "Water covered driveways and backed up toward homes.",
    1196551: "Floodwater reached the tops of rain boots on a driveway.",
    1196553: "Water closed Highway 169 between Karjala and Koski roads.",
    1196705: "Flooding forced several street closures in Floodwood.",
    1196556: "Sections of Highway 1 closed between Highway 65 and US Highway 53.",
    1196638: "Video showed at least 6 inches of fast-moving water on a street and sidewalk.",
    1196564: "Video showed flooded I-35 tunnels. Cars were stranded and the tunnels closed.",
    1196563: "Video showed water crossing a road and a yard near East Fourth Street.",
    1196703: "Floodwater reached Howard Gnesen Road.",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def warehouse():
    return serving.validate(json.loads(serving.OUTPUT.read_text(encoding="utf-8")))


def reconcile(lake, details, rows):
    """Compare IDs across detail files, then counts and ranks across the warehouse boundary."""
    require(len(lake) == len(details) == 809, "Expected 809 scoped records in each detail extract")
    require(len({r[0] for r in lake}) == 809 and all(r[0] is not None for r in lake),
            "Missing or repeated event ID")
    require(set(lake) == {r[:4] for r in details}, "Detail event keys disagree")
    require(all(r[4] is not None for r in details), "Missing episode ID")
    cells = Counter((f, h, m) for _, f, h, m in lake)
    totals = Counter((f, h) for _, f, h, _ in lake)
    require(len(rows) == 320 and {r["county_fips"] for r in rows} == {k[1] for k in lake},
            "Warehouse county coverage changed")
    expected_keys = {(f, h) for _, f, _, _ in lake for h in serving.HAZARDS}
    require(expected_keys == {(r["county_fips"], r["hazard"]) for r in rows},
            "Missing or duplicate warehouse group")
    for row in rows:
        f, h = row["county_fips"], row["hazard"]
        require(row["months"] == [cells[f, h, m] for m in range(1, 13)], "Monthly counts disagree")
        rank = 1 + sum(v > totals[f, h] for (_, hazard), v in totals.items() if hazard == h)
        require((row["reported_events"], row["county_rank"]) == (totals[f, h], rank),
                "Annual count or rank disagrees")

    flash = defaultdict(set)
    for _, f, h, _, ep in details:
        if h == HAZARD:
            flash[f].add(ep)
    (episode,) = flash[FIPS]
    counties = [dict(county_fips=r["county_fips"], county_name=r["county_name"].title(),
                     events=r["reported_events"], episodes=len(flash[r["county_fips"]]))
                for r in rows if r["hazard"] == HAZARD and r["reported_events"]]
    checks = dict(events=len(lake), episodes=len({r[4] for r in details}),
                  monthly=len(rows) * 12, annual=len(rows),
                  flash_events=sum(r[2] == HAZARD for r in details),
                  flash_episodes=len(set().union(*flash.values())),
                  episode_events=sum(r[4] == episode for r in details),
                  episode_flash_events=sum(r[4] == episode and r[2] == HAZARD for r in details))
    return episode, counties, checks


def report(row):
    event, begin, end, lat, lon, place, distance, direction, source = row
    require(event in DETAILS and begin.second == end.second == 0, "Unexpected report or time")
    place = {"TOWER MUNI ARPT": "Tower Municipal Airport", "MC KINLEY": "McKinley"}.get(place, place.title())
    location = f"{distance:g} mi {direction} of {place}" if distance else place
    return dict(event_id=event, start_date=begin.date().isoformat(), start=begin.strftime("%H:%M"),
                end_date=end.date().isoformat(), end=end.strftime("%H:%M"), lat=lat, lon=lon,
                location=location, source=source, detail=DETAILS[event])


def build(lake_path, noaa_path):
    import duckdb

    for path, expected in ((lake_path, LAKE_SHA), (noaa_path, noaa.SHA256)):
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f"Source changed: {path.name}")
    atlas = warehouse()
    # The lake artifact is already restricted to Minnesota. The national source is not.
    common = """
        SELECT CAST(EVENT_ID AS BIGINT) AS id,
               PRINTF('27%03d', CAST(CZ_FIPS AS INTEGER)) AS fips,
               LOWER(TRIM(EVENT_TYPE)) AS hazard, CAST(BEGIN_YEARMONTH AS INT) - 202400 AS m
               {columns}
        FROM {table}
        WHERE CAST(BEGIN_YEARMONTH AS INT) BETWEEN 202401 AND 202412
          AND UPPER(TRIM(CZ_TYPE)) = 'C'
          AND LOWER(TRIM(EVENT_TYPE)) IN ('flash flood','hail','thunderstorm wind','tornado')
    """
    with duckdb.connect() as db:
        db.read_parquet(str(lake_path), hive_partitioning=False).create_view("lake")
        db.read_parquet(str(noaa_path), hive_partitioning=False).create_view("national")
        lake = db.execute(common.format(columns="", table="lake")).fetchall()
        details = db.execute(common.format(columns=", CAST(EPISODE_ID AS BIGINT)", table="national")
                             + " AND CAST(STATE_FIPS AS INTEGER) = 27").fetchall()
        episode, counties, checks = reconcile(lake, details, atlas["rows"])
        # Get every scoped St. Louis flash flood before testing for a shared date or episode.
        # Keep lake coordinates. Require both detail sources to agree on start and end
        # timestamps, event text and coordinates before attaching the NOAA labels.
        events = db.execute("""
            SELECT CAST(l.EVENT_ID AS BIGINT), n.BEGIN_DATE_TIME, n.END_DATE_TIME,
                   l.BEGIN_LAT, l.BEGIN_LON, n.BEGIN_LOCATION,
                   n.BEGIN_RANGE, n.BEGIN_AZIMUTH, n.SOURCE, n.CZ_TIMEZONE
            FROM lake l JOIN national n ON l.EVENT_ID = n.EVENT_ID
            WHERE CAST(n.STATE_FIPS AS INT) = 27 AND CAST(n.CZ_FIPS AS INT) = 137
              AND UPPER(TRIM(n.CZ_TYPE)) = 'C' AND LOWER(TRIM(n.EVENT_TYPE)) = 'flash flood'
              AND CAST(n.BEGIN_YEARMONTH AS INT) BETWEEN 202401 AND 202412
              AND l.BEGIN_LAT = CAST(n.BEGIN_LAT AS DOUBLE)
              AND l.BEGIN_LON = CAST(n.BEGIN_LON AS DOUBLE)
              AND l.EVENT_NARRATIVE = n.EVENT_NARRATIVE
              AND PRINTF('%06d%02d%04d', l.BEGIN_YEARMONTH, l.BEGIN_DAY, l.BEGIN_TIME)
                  = STRFTIME(n.BEGIN_DATE_TIME, '%Y%m%d%H%M')
              AND PRINTF('%06d%02d%04d', l.END_YEARMONTH, l.END_DAY, l.END_TIME)
                  = STRFTIME(n.END_DATE_TIME, '%Y%m%d%H%M')
            ORDER BY n.BEGIN_DATE_TIME, CAST(l.EVENT_ID AS BIGINT)
        """).fetchall()
    require(len(events) == len(DETAILS) and {r[0] for r in events} == set(DETAILS),
            "Case detail differs between the two sources")
    (zone,) = {r[-1] for r in events}
    reports = [report(r[:-1]) for r in events]
    (day,) = {r["start_date"] for r in reports}
    return dict(episode_id=episode, date=day, timezone=zone, county_fips=FIPS, county_name="St. Louis",
                hazard=HAZARD, reports=reports, flash_counties=counties, checks=checks,
                provenance=dict(lake_revision=LAKE_REVISION, lake_sha256=LAKE_SHA,
                                noaa_generation=noaa.GENERATION, noaa_sha256=noaa.SHA256,
                                snapshot_id=atlas["snapshot_id"], rows_sha256=atlas["provenance"]["rows_sha256"]))


def digest(doc):
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate(doc):
    """Pin all event fields and reconciliations, including the manually summarized narratives."""
    require(digest(doc) == CASE_SHA, "Unexpected episode evidence. Review source changes before publishing.")
    atlas = warehouse()
    require(doc["provenance"]["rows_sha256"] == atlas["provenance"]["rows_sha256"],
            "Episode evidence belongs to a different warehouse export")
    return doc


def load(path=OUTPUT):
    return validate(json.loads(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake", type=Path, help="Original WeatherForge storm_events_mn.parquet")
    parser.add_argument("--noaa", type=Path, help="Pinned 2024 national NCEI Parquet object")
    parser.add_argument("--check", action="store_true", help="Verify the checked-in evidence without writing")
    args = parser.parse_args()
    if bool(args.lake) != bool(args.noaa) or not (args.check or args.lake):
        parser.error("Supply both --lake and --noaa for a rebuild, or --check for offline verification.")
    if args.lake:
        result = validate(build(args.lake, args.noaa))
        if args.check:
            require(result == load(), "Rebuilt case differs from the saved case")
        else:
            OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    else:
        result = load()
    print(f"PASS | {len(result['reports'])} St. Louis flash flood reports | NOAA episode {result['episode_id']}")
