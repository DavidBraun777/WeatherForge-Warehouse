"""Render the fixed 2024 Minnesota shortlist from the checked BigQuery export."""
from pathlib import Path

import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

FONT_DIR = Path(reportlab.__file__).resolve().parent / "fonts"
pdfmetrics.registerFont(TTFont("ReportSans", str(FONT_DIR / "Vera.ttf")))
pdfmetrics.registerFont(TTFont("ReportSansBold", str(FONT_DIR / "VeraBd.ttf")))
pdfmetrics.registerFontFamily("ReportSans", normal="ReportSans", bold="ReportSansBold")

INK = colors.HexColor("#14322f")
MUTED = colors.HexColor("#465f59")
ACCENT = colors.HexColor("#176c5d")
LIGHT = colors.HexColor("#deeee5")
BAR = colors.HexColor("#a9d4c0")
PAPER = colors.HexColor("#f6f7f2")
LINE = colors.HexColor("#cad8d0")
W, H = landscape(A4)
M = 34
WIDTH = W - 2 * M
REPO = "https://github.com/DavidBraun777/WeatherForge-Warehouse"
COMMIT = "cd72ad1cd04cb98010ce9962d588582198bdabf4"
HAZARDS = ("flash flood", "hail", "thunderstorm wind", "tornado")


def paragraph(c, body, x, top, width, size=10.6, leading=14.7):
    style = ParagraphStyle("body", fontName="ReportSans", fontSize=size,
                           leading=leading, textColor=MUTED)
    p = Paragraph(body, style)
    _, height = p.wrap(width, H)
    p.drawOn(c, x, top - height)
    return top - height


def text(c, value, x, y, size=10, bold=False, color=INK, right=False):
    c.setFillColor(color)
    c.setFont("ReportSansBold" if bold else "ReportSans", size)
    draw = c.drawRightString if right else c.drawString
    draw(x, y, str(value))


def page(c, number, label, title):
    c.setFillColor(PAPER)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    text(c, "WEATHERFORGE   /   MINNESOTA 2024", M, H - 29, 10, True, ACCENT)
    text(c, label, W - M, H - 29, 9, True, ACCENT, right=True)
    text(c, title, M, H - 61, 23, True)
    c.setStrokeColor(LINE)
    c.line(M, 30, W - M, 30)
    text(c, "David Braun   /   SEIS 732   /   NOAA Storm Events via BigQuery",
         M, 15, 8.5, color=MUTED)
    text(c, f"Verified December 2, 2026     |     {number} / 2",
         W - M, 15, 8.5, color=MUTED, right=True)


def panel(c, hazard, rows, x, top, width, height):
    """Keep the event values outside the bars so even a small count is legible."""
    c.setFillColor(colors.white)
    c.setStrokeColor(LINE)
    c.roundRect(x, top - height, width, height, 8, fill=1, stroke=1)
    text(c, hazard.title(), x + 13, top - 21, 14, True)
    text(c, f"{len(rows)} counties", x + width - 14, top - 20, 9,
         color=MUTED, right=True)
    text(c, "RANK", x + 13, top - 39, 8, True, MUTED)
    text(c, "COUNTY", x + 57, top - 39, 8, True, MUTED)
    text(c, "REPORTED EVENTS", x + 172, top - 39, 8, True, MUTED)
    maximum = max(row["reported_events"] for row in rows)
    spacing = min(17, (height - 68) / (len(rows) - 1))
    for index, row in enumerate(rows):
        y = top - 55 - index * spacing
        count = row["reported_events"]
        leader = row["county_rank"] == 1
        c.setFillColor(BAR if leader else LIGHT)
        c.roundRect(x + 172, y - 1.5, (width - 214) * count / maximum, 9.5,
                    1.8, fill=1, stroke=0)
        text(c, row["county_rank"], x + 19, y, 10, color=MUTED)
        text(c, row["county_name"].title(), x + 57, y, 10, bold=leader)
        text(c, count, x + width - 14, y, 10, True, right=True)


def rankings(c, summary):
    page(c, 1, "COUNTY RANKINGS", "Review St. Louis County’s June flash floods first")
    paragraph(c,
              "St. Louis County led with "
              "<b>32 reported flash floods</b> in 2024, followed by Itasca with <b>5</b>. "
              "The frozen baseline replay places all 32 in June. "
              "Insurance analysts should check which reports share a storm system before choosing a scenario for a preparedness exercise.",
              M, H - 72, WIDTH, 10.8, 15)
    report = summary["current_report"][0]
    rows = summary["leading_counties"]
    metrics = (
        (report["reported_events"], "events across the four hazards"),
        (report["represented_counties"], "counties with eligible reports"),
        (report["hazards"], "hazards in scope"),
        (len(rows), "county and hazard pairs shown"),
    )
    box_width = (WIDTH - 36) / 4
    for i, (value, label) in enumerate(metrics):
        x = M + i * (box_width + 12)
        c.setFillColor(colors.white)
        c.setStrokeColor(LINE)
        c.roundRect(x, H - 164, box_width, 49, 8, fill=1, stroke=1)
        text(c, value, x + 12, H - 138, 21, True)
        text(c, label, x + 12, H - 153, 8.7, color=MUTED)

    panel_width = (WIDTH - 14) / 2
    for index, hazard in enumerate(HAZARDS):
        subset = sorted((r for r in rows if r["hazard"] == hazard),
                        key=lambda r: (r["county_rank"], r["county_fips"]))
        x = M + (index % 2) * (panel_width + 14)
        top, height = (H - 177, 157) if index < 2 else (H - 345, 175)
        panel(c, hazard, subset, x, top, panel_width, height)

    paragraph(c,
              "<b>Compare the printed counts across panels.</b> Bars use a separate scale for each hazard. "
              "The tables show ranks 1 through 5, including ties, from 320 annual county and hazard pairs. "
              "A missing county may fall below the cutoff or outside the source coverage.",
              M, 65, WIDTH, 9.5, 12.5)
    c.showPage()


def comparison(c):
    c.setFillColor(colors.white)
    c.rect(M, H - 166, WIDTH, 88, fill=1, stroke=0)
    c.setFillColor(LIGHT)
    c.rect(M, H - 166, WIDTH, 36, fill=1, stroke=0)
    x1, x2, x3 = M + 12, M + 207, M + 246
    for label, x in (("SHORTLIST RULE", x1), ("ROWS", x2 - 26),
                     ("WHAT THE ANALYST SEES", x3)):
        text(c, label, x, H - 93, 8, True, MUTED)
    text(c, "First five rows per hazard", x1, H - 116, 10, True)
    text(c, "20", x2, H - 116, 11, True, right=True)
    paragraph(c, "Taking the highest counts first and breaking ties by lowest county FIPS drops "
              "<b>Winona</b> for flash floods and <b>Mower, St. Louis and Waseca</b> for tornadoes.",
              x3, H - 99, WIDTH - 260, 9.8, 12.5)
    text(c, "Ranks 1 through 5", x1, H - 151, 10, True, ACCENT)
    text(c, "24", x2, H - 151, 11, True, ACCENT, right=True)
    paragraph(c, "This report keeps both counties tied for fifth in flash floods and all seven "
              "tied for second in tornadoes. County codes only set the display order within a tie.",
              x3, H - 135, WIDTH - 260, 9.8, 12.5)


def evidence_links(c):
    links = (
        ("Raw counts", "evidence/p2_20261201_01/run-summary.json"),
        ("Curated facts", "sql/03_curate.sql"),
        ("Serving SQL", "sql/05_serving.sql"),
        ("Export SQL", "sql/11_evidence.sql"),
        ("Published results and replay", "evidence/p3_20261202_01/run-summary.json"),
        ("Independent check", "evidence/p3_20261202_01/report-check.json"),
        ("Refresh guide", "docs/p2-build.md"),
    )
    widths = [pdfmetrics.stringWidth(label, "ReportSans", 9) for label, _ in links]
    gap = (WIDTH - sum(widths)) / (len(widths) - 1)
    x = M
    for (label, path), width in zip(links, widths):
        text(c, label, x, 47, 9, color=ACCENT)
        c.setStrokeColor(ACCENT)
        c.setLineWidth(0.5)
        c.line(x, 45.5, x + width, 45.5)
        c.linkURL(f"{REPO}/blob/{COMMIT}/{path}", (x, 43, x + width, 58), relative=0)
        x += width + gap


def verification(c):
    page(c, 2, "METHOD AND EVIDENCE", "A five-row limit would hide four tied results")
    comparison(c)
    width = (WIDTH - 35) / 2
    right = M + width + 35

    def section(x, top, heading, *bodies):
        text(c, heading, x, top, 13, True)
        y = top - 12
        for body in bodies:
            y = paragraph(c, body, x, y, width) - 9
        return y - 16

    y = section(M, H - 194, "How 885 eligible rows became 809 events",
                "Of 85,896 NOAA rows for 2024, <b>885</b> cover Minnesota "
                "(state FIPS 27), use county codes (type C) and match one of the four hazards on page 1.",
                "The <b>39 repeated event IDs</b> can have several locations. The warehouse checks "
                "county, hazard and start time, then keeps one fact per event ID "
                "per capture. Counting every eligible row would overstate the total by <b>76 events "
                "(9.4%)</b>.")
    section(M, y, "Where the June count comes from",
            "Each St. Louis flash flood (county FIPS 27137) adds one to "
            "its start month. The annual view sums 12 months and ranks "
            "counties by count within each hazard.",
            "The published annual count is <b>32</b>. The frozen replay of the "
            "same input shows <b>32 for June and 32 for the year</b>. The "
            "saved export includes this test case and omits the full monthly series.",
            "In the test copy, changing one event's state code from 27 to 55 "
            "lowered June to <b>31</b>. Rank stayed first. Restoring the code "
            "returned June to <b>32</b>. Counts reveal a change that rank alone hides.")

    y = section(right, H - 194, "What the checks covered",
                "AI assisted with the SQL and report. An independent BigQuery "
                "query counted distinct IDs from Raw. It found <b>zero differences</b> "
                "across 3,840 monthly counts and 320 annual counts and ranks. "
                "All 24 published entries also match the earlier Curated rankings, including counties tied at the cutoff.")
    y = section(right, y, "When to refresh",
                "The warehouse captured NOAA data on <b>December 1, 2026</b> "
                "and verified the results on <b>December 2</b>. This PDF uses "
                "the fixed export p2_20261201_01. It opens without a BigQuery login.",
                "For later NOAA corrections, retain a new capture, repeat the "
                "checks, publish it and export the rankings. Update the report's "
                "capture ID, dates and checks, then rebuild and verify every row.")
    section(right, y, "What these rankings leave out",
            "The 80 counties reflect coverage in this capture. Reporting may "
            "be incomplete. Estimating insured losses would require severity, "
            "property exposure and claims data.")
    evidence_links(c)
    c.showPage()


def build_pdf(base, summary):
    """Render the verified, capture-specific report with stable PDF metadata."""
    destination = Path(base) / "report" / "WeatherForge_Historical_Report.pdf"
    c = canvas.Canvas(str(destination), pagesize=(W, H), invariant=1)
    c.setTitle("WeatherForge | Minnesota 2024 storm reports by county")
    c.setAuthor("David Braun")
    c.setSubject("NOAA Storm Events via BigQuery | December 2026 capture p2_20261201_01")
    rankings(c, summary)
    verification(c)
    c.save()
    return destination
