"""Offline, accessible browser edition of the fixed WeatherForge report."""

from html import escape

EVIDENCE = ("https://github.com/DavidBraun777/WeatherForge-Warehouse/blob/"
            "cd72ad1cd04cb98010ce9962d588582198bdabf4")
HAZARDS = ("flash flood", "hail", "thunderstorm wind", "tornado")


def _panel(hazard, records):
    # This ordering only breaks display ties. The saved SQL rank never changes.
    rows = sorted((r for r in records if r["hazard"] == hazard),
                  key=lambda r: (-r["reported_events"], r["county_fips"]))
    maximum = rows[0]["reported_events"]
    title = escape(hazard.capitalize())
    heading = "heading-" + hazard.replace(" ", "-")
    body = []
    for position, row in enumerate(rows, 1):
        mark = ' class="beyond-five"' if position > 5 else ""
        count = row["reported_events"]
        width = 100 * count / maximum
        body.append(f"""<tr{mark}>
<td class="rank">{row['county_rank']}</td>
<th scope="row">{escape(row['county_name'].title())} <small>FIPS {escape(row['county_fips'])}</small></th>
<td class="count"><div><span aria-hidden="true" style="width:{width:.4f}%"></span><strong>{count}</strong></div></td>
</tr>""")
    return f"""<section class="hazard-panel" data-hazard="{escape(hazard)}" aria-labelledby="{heading}">
<div class="head"><h3 id="{heading}">{title}</h3><span>{len(rows)} counties</span></div>
<table>
<caption class="sr">Minnesota {title.lower()} events in 2024, ranks one through five with ties</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">County</th><th scope="col">Events</th></tr></thead>
<tbody>{''.join(body)}</tbody>
</table></section>"""


def render_html(summary):
    """Render a previously validated December capture. All rows exist without JS."""
    rows = summary["leading_counties"]
    report = summary["current_report"][0]
    baseline = next(p for p in summary["phases"] if p["phase"] == "baseline")
    floods = {r["county_name"]: r["reported_events"] for r in rows
              if r["hazard"] == "flash flood"}
    panels = "\n".join(_panel(hazard, rows) for hazard in HAZARDS)
    options = "".join(f'<option value="{h}">{h.capitalize()}</option>' for h in HAZARDS)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>WeatherForge | Minnesota storm reports, 2024</title>
<style>{_STYLES}</style>
</head>
<body>
<main>
<header>
<div class="brand"><svg aria-hidden="true" width="34" height="25" viewBox="0 0 34 25" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><path d="M2 9h17a4 4 0 1 0-4-4M2 14h25a4 4 0 1 0-4-4M6 19h11a3 3 0 1 1-3 3"/></svg>WeatherForge</div>
<div class="links"><a href="WeatherForge_Historical_Report.pdf">Open PDF</a><a href="leading_counties.csv" download>Download CSV · {len(rows)} rows</a></div>
</header>
<section class="intro">
<div>
<p class="kicker">Insurance preparedness &nbsp; / &nbsp; Historical review</p>
<h1>Minnesota storm reports, 2024</h1>
<p>Which counties had the most reported events for each hazard? Insurance analysts can use these rankings to choose a case for an exercise.</p>
<p class="scope"><strong>{report['reported_events']}</strong> distinct events &nbsp;·&nbsp; <strong>{report['represented_counties']}</strong> counties &nbsp;·&nbsp; <strong>{report['hazards']}</strong> hazards</p>
</div>
<aside>
<p class="kicker">Suggested flash flood exercise</p>
<h2>St. Louis County in June</h2>
<p>The published annual ranking shows <b>{floods['ST. LOUIS']} events</b> in St. Louis County and <b>{floods['ITASCA']}</b> in Itasca, the runner-up.</p>
<p>In a replay of the frozen source, all {baseline['selected_month_events']} St. Louis flash floods began in June 2024. Check which reports came from the same storm before choosing a scenario. <a href="#trace">Trace the count</a></p>
</aside>
</section>
<section aria-labelledby="ranking-title">
<div class="head controls">
<h2 id="ranking-title">Annual county rankings</h2>
<div id="selector" hidden>
<label for="hazard">Hazard</label>
<select id="hazard" aria-controls="panels"><option value="all">All hazards</option>{options}</select>
</div>
</div>
<p class="guide">Ranks 1–5 include ties. Each chart scales to its own leader. Use the printed counts to compare hazards.</p>
<div class="compare" hidden>
<label><input type="checkbox" id="compare" aria-controls="panels"> Highlight rows a five-county limit would drop</label>
<span id="status" role="status" aria-live="polite"></span>
</div>
<div id="panels">{panels}</div>
</section>
<section class="reading">
<article>
<h2>Why keep the ties?</h2>
<p>Taking only five counties per hazard would cut the list from <b>24 to 20</b> entries. Sorting by event count from highest to lowest and then by ascending county code would exclude Winona, tied for fifth in flash floods. It would also exclude Mower, St. Louis and Waseca, all tied for second in tornadoes.</p>
<p>Keeping shared ranks lets the analyst consider every tied county. A missing county may fall below the cutoff or outside the captured coverage. Do not assume zero events.</p>
</article>
<article id="trace">
<h2>How June adds up</h2>
<p>For St. Louis County (FIPS 27137), the warehouse groups distinct flash flood events by their recorded start month. It sums all 12 months for the annual count. The published shortlist shows annual figures only.</p>
<p>The <a href="{EVIDENCE}/evidence/p3_20261202_01/run-summary.json">frozen replay</a> supplies the June detail. In that test copy, moving one event outside Minnesota reduced both June and the year from 32 to 31. St. Louis still ranked first. Restoring the record returned both counts to 32.</p>
</article>
</section>
<section class="methods" aria-labelledby="source-title">
<h2 id="source-title">Source and coverage</h2>
<p>NOAA Storm Events in BigQuery, <code>{escape(summary['replay_input'][0]['original_source'])}</code>. Filters select Minnesota (state FIPS 27), county records (<code>cz_type = 'C'</code>) and the four hazards above. FIPS is the geographic code identifying each county.</p>
<p>Of 85,896 source rows, 885 qualify. Multiple locations can refer to one event, so the warehouse counts each eligible event ID once per capture. The full total of 809 includes counties below the displayed ranks. It stays fixed when you select a hazard.</p>
<p>These reports cannot establish reporting completeness, insured losses or future risk. Estimating losses would require exposure, severity and claims data. The saved shortlist includes 24 of the 320 annual county and hazard combinations. The full monthly series is outside this export.</p>
<p>The warehouse captured <code>{escape(report['snapshot_id'])}</code> on December 1, 2026 and verified the results on December 2, 2026. This file stays fixed when opened. For later NOAA corrections, validate and publish a new capture, export its rankings and rebuild the report.</p>
<nav aria-label="Warehouse evidence">
<a href="{EVIDENCE}/sql/05_serving.sql">Ranking SQL</a>
<a href="{EVIDENCE}/evidence/p3_20261202_01/lineage-trace.json">Source counts</a>
<a href="{EVIDENCE}/evidence/p3_20261202_01/report-check.json">Independent checks</a>
<a href="{EVIDENCE}/docs/p2-build.md">Warehouse run instructions</a>
</nav>
</section>
<footer>David Braun &nbsp; · &nbsp; WeatherForge Warehouse &nbsp; · &nbsp; SEIS 732</footer>
</main>
<script>{_SCRIPT}</script>
</body>
</html>
"""


_SCRIPT = """
const selector = document.getElementById("hazard");
const compare = document.getElementById("compare");
const panels = document.getElementById("panels");
const statusText = document.getElementById("status");
function updateView() {
  let visible = 0, omitted = 0;
  for (const panel of panels.children) {
    panel.hidden = selector.value !== "all" && panel.dataset.hazard !== selector.value;
    if (!panel.hidden) {
      visible += panel.querySelectorAll("tbody tr").length;
      omitted += panel.querySelectorAll(".beyond-five").length;
    }
  }
  panels.classList.toggle("single", selector.value !== "all");
  panels.classList.toggle("highlight", compare.checked);
  const selected = selector.options[selector.selectedIndex].text;
  statusText.textContent = selected + " · " + visible + " rows" +
    (compare.checked ? " · " + omitted + " would be dropped" : "");
}
document.getElementById("selector").hidden = false;
document.querySelector(".compare").hidden = false;
selector.addEventListener("change", updateView);
compare.addEventListener("change", updateView);
updateView();
"""

_STYLES = """
:root{--ink:#12332f;--muted:#47645f;--green:#116957;--line:#ccdbd3;--paper:#f6f8f4}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--paper);font:1rem/1.55 system-ui,sans-serif;color:var(--ink)}
main{max-width:1160px;margin:auto;padding:0 36px}
h1,h2,h3,p{margin:0}
h1,h2,h3{line-height:1.13;letter-spacing:-.035em;text-wrap:balance}
h1{font:normal clamp(2.45rem,4.7vw,3.8rem)/1.02 Georgia,serif;letter-spacing:-.048em;margin:12px 0 16px}
h2{font-size:1.5rem}
h3{font-size:1.25rem}
p{color:var(--muted)}
p+p{margin-top:.8em}
a{color:var(--green);text-underline-offset:3px}
a:hover{text-decoration-thickness:2px}
:focus-visible{outline:3px solid #b66a00;outline-offset:4px}
code{overflow-wrap:anywhere;color:var(--ink);font-size:.92em}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
header,.head,.compare,.brand,.links,nav{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{padding:19px 0;border-bottom:1px solid var(--line)}
.brand{font-weight:800;font-size:1.23rem;line-height:1;letter-spacing:-.045em;gap:9px}
.brand svg{color:var(--green)}
.links,nav{gap:10px 22px;font-size:.84rem;font-weight:650;justify-content:start}
.intro,.reading,#panels{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
.intro{padding:32px 0;gap:5%;align-items:center}
.kicker{color:var(--green);font-size:.69rem;font-weight:750;letter-spacing:.11em;text-transform:uppercase}
.scope{font-size:.95rem;color:var(--ink);margin-top:17px}
.scope strong{font-variant-numeric:tabular-nums;font-size:1.15em}
aside{background:var(--ink);color:white;padding:25px 28px;border-radius:13px}
aside .kicker{color:#ffda89}
aside h2{margin:9px 0 13px}
aside p{font-size:.91rem;color:#e2f0eb}
aside a{color:#c0efdb}
.controls{border-top:1px solid var(--line);padding:22px 0 7px}
#selector{font-size:.88rem;font-weight:650}
select{background:white;color:var(--ink);font:inherit;border:1px solid #879f99;border-radius:6px;padding:9px;margin-left:5px;cursor:pointer}
.guide,.compare,.reading,.methods{font-size:.9rem}
.compare{font-size:.86rem;color:var(--green);margin-top:12px}
.compare label{cursor:pointer;display:flex;align-items:center;gap:8px;font-weight:600}
input{width:17px;height:17px;margin:0;accent-color:var(--green);flex-shrink:0;cursor:pointer}
#status{color:var(--muted);font-variant-numeric:tabular-nums}
#panels{gap:18px;margin:16px 0 30px}
#panels.single{grid-template-columns:1fr}
.hazard-panel{padding:19px 21px 13px;border:1px solid var(--line);border-radius:11px;background:white}
.head span{font-size:.78rem;color:var(--muted)}
table{margin-top:10px;width:100%;border-collapse:collapse;table-layout:fixed;text-align:left;overflow-wrap:anywhere;font-size:.92rem;font-variant-numeric:tabular-nums}
thead th{font-size:.68rem;text-transform:uppercase;letter-spacing:.075em;color:var(--muted);font-weight:650}
thead th:first-child{width:48px}
thead th:last-child{text-align:right;width:44%}
th,td{padding:6px 3px}
tbody tr{border-top:1px solid #e1eae5}
tbody th{font-weight:600}
small{display:inline-block;margin-left:.4em;font-size:.7rem;color:var(--muted);font-weight:400;white-space:nowrap}
.rank{padding-left:11px;color:var(--muted)}
.count{padding-right:0}
.count div{position:relative;padding-right:36px}
.count span{display:block;height:12px;border-radius:0 2px 2px 0;background:#73af9d}
tbody tr:first-child .count span{background:var(--green)}
.count strong{position:absolute;right:0;top:50%;transform:translateY(-50%)}
.highlight .beyond-five{background:#fff0cc;box-shadow:inset 4px 0 #99570a}
.highlight .beyond-five .count span{background:#a36011}
.highlight .beyond-five .rank::after{content:"*";color:#75450b;font-weight:bold}
.reading{gap:5%;border-top:1px solid var(--line);padding:25px 0}
.reading h2,.methods h2{font-size:1.15rem;margin-bottom:10px}
.methods{background:#e8f0e9;padding:22px 24px;border-radius:10px}
nav{margin-top:17px}
footer{font-size:.78rem;color:var(--muted);padding:20px 0 32px}
@media(max-width:1000px){
  main{padding:0 24px}
  small{display:block;margin:0}
  .intro{gap:3%}
  aside{padding:20px}
  .hazard-panel{padding:16px}
}
@media(max-width:775px){
  .intro,.reading,#panels{grid-template-columns:1fr;gap:18px}
  .intro{padding:24px 0}
  .compare{gap:6px}
  main{padding:0 16px}
  .links,nav{gap:10px 16px}
  .methods{padding:18px}
}
@media(max-width:440px){
  h1{font-size:2.2rem}
  .scope{font-size:.84rem}
  .hazard-panel{padding:14px 12px}
  thead th:first-child{width:41px}
  thead th:last-child{width:39%}
  .count div{padding-right:27px}
  .rank{padding-left:8px}
  .kicker{font-size:.64rem;letter-spacing:.06em}
  .head{gap:6px}
  h3{font-size:1.1rem}
  #selector label{display:block}
  select{margin:3px 0}
}
@media print{
  body{background:white;font-size:10pt;print-color-adjust:exact;-webkit-print-color-adjust:exact}
  main{padding:0}
  .links,#selector,.compare{display:none}
  #panels,#panels.single{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
  .hazard-panel,.hazard-panel[hidden]{display:block!important;padding:10px;break-inside:avoid}
  .highlight .beyond-five{background:white;box-shadow:none}
  .highlight .beyond-five .count span{background:#73af9d}
  .highlight .beyond-five .rank::after{content:none}
  .reading,article,aside,.methods{break-inside:avoid}
  .intro{grid-template-columns:1fr 1fr;padding:12px 0}
  h1{font-size:24pt}
  h2,h3{font-size:13pt}
  .scope,aside p,table,.guide,.reading,.methods{font-size:9pt}
  th,td{padding:3px}
  small{font-size:7pt}
}
"""
