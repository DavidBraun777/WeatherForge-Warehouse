"""A loopback-only Shiny sensitivity analysis of two verified Parquet tables."""
import argparse
import calendar
from collections import defaultdict, namedtuple
import csv
import io
from pathlib import Path
import sys

import duckdb
from shiny import App, reactive, render, ui
import uvicorn

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import parquet_exports as parquet  # noqa: E402

SQL = (HERE / "omit_month.sql").read_text(encoding="utf-8")
MONTHS = {str(i): calendar.month_name[i] for i in range(1, 13)}
T = ui.tags


def load():
    """Run fixed SQL once. Browser inputs never reach DuckDB or the filesystem."""
    manifest = parquet.verify()
    cases = defaultdict(list)
    with duckdb.connect(config=parquet.CONFIG) as db:
        for view, name in (("annual", parquet.RANK), ("monthly", parquet.MONTH)):
            db.read_parquet(str(parquet.DATA / name), hive_partitioning=False).create_view(view)
        result = db.execute(SQL)
        Row = namedtuple("Row", [d[0] for d in result.description])
        for row in map(Row._make, result.fetchall()):
            cases[row.hazard, str(row.omitted_month)].append(row)
    if len(cases) != 48 or any(len(rows) != 80 for rows in cases.values()):
        raise ValueError("Expected 48 scenarios covering all 80 represented counties")
    return manifest, dict(cases)


MANIFEST, CASES = load()
HAZARDS = {h: h.capitalize() for h, _ in CASES}
COUNTIES = dict(sorted(((r.county_fips, r.county_name.title()) for r in next(iter(CASES.values()))),
                       key=lambda pair: pair[1]))
LOGO = ui.HTML("""
<svg aria-hidden="true" width="36" height="32" viewBox="0 0 42 36" fill="none"
 stroke="currentColor" stroke-width="3.5" stroke-linecap="round">
 <circle cx="31" cy="8" r="6" fill="#f6b667" stroke="none"/>
 <path d="M3 7l8 9 6-7 9 10 3-3M3 21q7 5 16 2t19-2M5 29q7 4 16 1t15-2"/>
</svg>""")

page = ui.page_fluid(
    T.style((HERE / "workbench.css").read_text(encoding="utf-8")),
    T.header(T.div(T.strong(LOGO, "WeatherForge"), T.span("Analyst workbench"),
                   T.small("Local Parquet"), class_="wrap mast")),
    T.main(
        T.p("Minnesota   /   2024   /   Sensitivity analysis", class_="kicker"),
        T.h1("How much does ", ui.output_text("month_name", inline=True), " matter?"),
        T.p("Omit one month and compare county rankings. The published counts stay intact.", class_="lead"),
        T.section(
            ui.input_select("hazard", "Hazard", HAZARDS, selected="flash flood"),
            ui.input_select("month", "Month to omit", MONTHS, selected="6"),
            ui.download_button("download", "Download all 80 counties", class_="export"),
            class_="controls cardish",
        ),
        ui.output_ui("distribution", **{"aria-live": "polite"}),
        T.div(
            T.section(ui.output_ui("rankings"), class_="cardish board"),
            T.section(
                T.h2("Compare two counties"),
                T.div(ui.input_select("county_a", "County A", COUNTIES, selected="27137"),
                      ui.input_select("county_b", "County B", COUNTIES, selected="27169"), class_="picker"),
                ui.output_ui("comparison", **{"aria-live": "polite"}),
                T.p("A dash means zero remaining reports. The seven counties outside coverage "
                    "are excluded throughout.", class_="note"),
                class_="cardish pair",
            ), class_="grid",
        ),
        T.details(
            T.summary("Inspect the DuckDB query"),
            T.p("The annual and monthly views read county_hazard_rank.parquet and "
                "county_hazard_month.parquet. Rank is one plus the number of counties with more "
                "reports. Ties share a rank. FIPS orders ties for display."),
            T.pre(T.code(SQL)),
            T.p(f"Published BigQuery snapshot {MANIFEST['snapshot_id']} · exported December 17, 2026. "
                "Shiny reads the verified local copy at startup."),
            class_="cardish method",
        ),
        T.footer("One report represents one distinct event ID. Several reports may describe the same "
                 "weather episode. The omitted month illustrates how missing records affect rankings."),
        class_="wrap",
    ),
    title="WeatherForge · Analyst workbench", lang="en",
)


def profile(row):
    label = COUNTIES[row.county_fips]
    rank = str(row.scenario_rank) if row.scenario_rank else "—"
    return T.div(
        T.h3(label), T.small(f"FIPS {row.county_fips}"),
        T.div(T.div(T.span("Published"), T.strong(str(row.annual_events)), T.small(f"Rank {row.annual_rank}")),
              T.div(T.span("Omitted"), T.strong(str(row.omitted_events)), T.small(calendar.month_name[row.omitted_month])),
              T.div(T.span("Remaining"), T.strong(str(row.remaining_events)), T.small(f"Rank {rank}")),
              class_="metrics"), class_="profile", **{"data-fips": row.county_fips},
    )


def server(input, output, session):
    @reactive.calc
    def selected():
        return CASES[input.hazard(), input.month()]

    @render.text
    def month_name():
        return MONTHS[input.month()]

    @render.ui
    def distribution():
        totals = {m: sum(r.omitted_events for r in CASES[input.hazard(), m]) for m in MONTHS}
        highest = max(totals.values())
        month = input.month()
        total, omitted = sum(totals.values()), totals[month]
        bars = []
        for m, value in totals.items():
            bars.append(T.div(
                T.b(str(value)), T.i(style=f"height:{70 * value / highest:.1f}px"),
                T.span(MONTHS[m][:3]), class_="bar excluded" if m == month else "bar",
                title=f"{MONTHS[m]} · {value} reports",
            ))
        return T.section(
            T.div(T.p(f"{HAZARDS[input.hazard()]}  /  Statewide", class_="kicker"),
                  T.h2(f"{total - omitted} of {total} reports remain"),
                  T.p(f"{MONTHS[month]} accounts for {omitted} reports ({omitted / total:.1%}). "
                      "The chart shows all twelve start months.")),
            T.div(*bars, class_="bars"), class_="cardish overview",
        )

    @render.ui
    def rankings():
        rows = [r for r in selected() if r.scenario_rank and r.scenario_rank <= 5]
        leaders = [r for r in rows if r.scenario_rank == 1]
        text = (f"{len(leaders)} counties tie for first." if len(leaders) > 1
                else f"{COUNTIES[leaders[0].county_fips]} ranks first.")
        return T.div(
            T.h2(f"Ranks without {MONTHS[input.month()]}"),
            T.p(text + " Showing ranks 1–5 with ties.", class_="sub"),
            T.table(
                T.thead(T.tr(*(T.th(col, scope="col") for col in
                               ("County", "Annual rank", "New rank", "Reports left")))),
                T.tbody(*(T.tr(
                    T.th(COUNTIES[r.county_fips], scope="row"), T.td(str(r.annual_rank)),
                    T.td(str(r.scenario_rank)), T.td(str(r.remaining_events)),
                    class_="leader" if r.scenario_rank == 1 else "",
                ) for r in rows)),
            ),
        )

    @render.ui
    def comparison():
        by_id = {r.county_fips: r for r in selected()}
        first, second = input.county_a(), input.county_b()
        if first == second:
            return T.div(profile(by_id[first]), T.p("Select a different county for the second profile."))
        return T.div(profile(by_id[first]), profile(by_id[second]))

    @render.download_button(filename=lambda: f"weatherforge_{selected()[0].hazard.replace(' ', '_')}"
                                      f"_2024_without_{selected()[0].omitted_month:02}.csv",
                     media_type="text/csv")
    def download():
        rows = selected()
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(rows[0]._fields)
        writer.writerows(rows)
        yield stream.getvalue()


def local_app(port):
    """Restrict HTTP and WebSocket requests to the loopback origin we serve."""
    shiny = App(page, server)
    host = f"127.0.0.1:{port}".encode()

    async def guarded(scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            headers = dict(scope["headers"])
            origin = headers.get(b"origin")
            if (headers.get(b"host") != host or (origin and origin != b"http://" + host)
                    or (scope["type"] == "websocket" and not origin)):
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                else:
                    await send({"type": "http.response.start", "status": 403, "headers": []})
                    await send({"type": "http.response.body", "body": b"Forbidden"})
                return
        await shiny(scope, receive, send)
    return guarded


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Choose an unprivileged port from 1024 to 65535")
    uvicorn.run(local_app(args.port), host="127.0.0.1", port=args.port,
                proxy_headers=False, access_log=False)
