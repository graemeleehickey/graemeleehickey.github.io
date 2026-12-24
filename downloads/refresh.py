import argparse
import base64
import csv
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from itertools import accumulate
from pathlib import Path
from subprocess import check_output


ROOT = Path(__file__).resolve().parent.parent
CHART_DIR = ROOT / "downloads"
R_LOGO = ROOT / "downloads" / "r-logo.png"
SNAPSHOT = ROOT / "downloads" / "monthly-counts.csv"
CRANLOGS = "https://cranlogs.r-pkg.org"
FIRST_DAY = date(2012, 10, 1)

packages = [
    ("joineRML", "#FF4D8D"),
    ("joineR", "#59D8FF"),
    ("bayesDP", "#FFB84D"),
    ("bayesCT", "#A58BFF"),
    ("adaptDiag", "#64E6A6"),
    ("goldilocks", "#FFE66D"),
    ("rqualify", "#FF8C69"),
]

def read_cranlogs(path):
    return json.loads(check_output([
        "curl", "--fail", "--silent", "--show-error", "--location",
        "--retry", "2", "--max-time", "60", f"{CRANLOGS}/{path}",
    ]))


def month_end(day):
    next_month = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
    return next_month - timedelta(days=1)


def monthly_counts():
    # The all-package total identifies the most recent date ingested by CRANlogs.
    latest, = read_cranlogs("downloads/total/last-day")
    end = date.fromisoformat(latest["end"])
    today = datetime.now(timezone.utc).date()
    if not 1 <= (today - end).days <= 7 or latest["downloads"] <= 0:
        raise ValueError(f"CRANlogs has no recent complete day (reported {end})")

    names = [package for package, _ in packages]
    results = read_cranlogs(f"downloads/daily/{FIRST_DAY}:{end}/{','.join(names)}")
    if sorted(item["package"] for item in results) != sorted(names):
        raise ValueError("CRANlogs did not return exactly the seven requested packages")

    monthly = {}
    for item in results:
        package = item["package"]
        if item["start"] != FIRST_DAY.isoformat() or item["end"] != end.isoformat():
            raise ValueError(f"Unexpected date range for {package}")
        totals = defaultdict(int)
        previous = FIRST_DAY - timedelta(days=1)
        for record in item["downloads"]:
            day = date.fromisoformat(record["day"])
            count = record["downloads"]
            if not previous < day <= end or type(count) is not int or count < 0:
                raise ValueError(f"Invalid daily record for {package} on {day}")
            totals[min(month_end(day), end)] += count
            previous = day
        if not sum(totals.values()):
            raise ValueError(f"No downloads returned for {package}")
        monthly[package] = totals

    rows = [{"date": FIRST_DAY, **dict.fromkeys(names, 0)}]
    month = FIRST_DAY
    while month <= end:
        day = min(month_end(month), end)
        rows.append({"date": day, **{name: monthly[name].get(day, 0) for name in names}})
        month = day + timedelta(days=1)
    return rows


def format_date(day):
    return f"{day.day} {day:%B %Y}"


def load_counts():
    names = [package for package, _ in packages]
    with SNAPSHOT.open(encoding="utf-8", newline="") as saved:
        return [
            {"date": date.fromisoformat(row["date"]), **{name: int(row[name]) for name in names}}
            for row in csv.DictReader(saved)
        ]


def save_counts(rows):
    names = [package for package, _ in packages]
    with SNAPSHOT.open("w", encoding="utf-8", newline="") as saved:
        writer = csv.DictWriter(saved, fieldnames=["date", *names], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


parser = argparse.ArgumentParser(description="Build the chart and table of CRANlogs downloads.")
parser.add_argument("--cached", action="store_true", help="Use the saved monthly counts without fetching new data.")
args = parser.parse_args()
if args.cached:
    rows = load_counts()
else:
    rows = monthly_counts()
    if SNAPSHOT.exists() and rows[-1]["date"] < load_counts()[-1]["date"]:
        raise ValueError("CRANlogs returned an earlier end date than the saved counts")
    save_counts(rows)

r_logo_uri = "data:image/png;base64," + base64.b64encode(R_LOGO.read_bytes()).decode("ascii")
dates = [row["date"] for row in rows]
start_date, end_date = dates[0], dates[-1]
monthly = {package: [row[package] for row in rows[1:]] for package, _ in packages}
cumulative = {package: list(accumulate([0, *values])) for package, values in monthly.items()}
cumulative_totals = {package: values[-1] for package, values in cumulative.items()}
monthly_totals = {package: values[-1] for package, values in monthly.items()}
partial_month = end_date != month_end(end_date)
month_name = end_date.strftime("%B %Y")


def render_chart(series, dates, *, measure):
    totals = {package: values[-1] for package, values in series.items()}
    current_total = sum(totals.values())
    is_monthly = measure == "Monthly"
    partial = is_monthly and partial_month
    total_label = "COMBINED TOTAL"
    if is_monthly:
        total_label = "MONTH TO DATE" if partial else "LATEST MONTH"
    partial_note = " · Dashed segments show a partial month" if partial else ""
    description = f"{measure} downloads for seven R packages from {format_date(start_date)} to {format_date(end_date)}."
    if is_monthly:
        description += f" Latest month total: {current_total:,} for {month_name}."
        if partial:
            description += f" The latest month is partial, through {format_date(end_date)}."
    else:
        description += f" Combined total: {current_total:,}."
    W, H = 1800, 1100
    left, top = 150, 305
    chart_w, chart_h = 1300, 610
    label_x = 1515
    highest = max(max(values) for values in series.values())
    target_step = highest / 8
    magnitude = 10 ** max(0, math.floor(math.log10(target_step)))
    y_step = next(unit * magnitude for unit in (1, 2, 4, 5, 8, 10) if unit * magnitude >= target_step)
    max_y = max(2, math.ceil(highest * 1.04 / y_step)) * y_step

    def esc(text):
        return (
            str(text)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    def x_date(d):
        return left + (d - start_date).days / (end_date - start_date).days * chart_w

    def y_value(v):
        return top + chart_h - (v / max_y) * chart_h

    def path_for(values, point_dates):
        points = [(x_date(d), y_value(v)) for d, v in zip(point_dates, values)]
        commands = [f"M {points[0][0]:.1f},{points[0][1]:.1f}"]
        commands += [f"L {x:.1f},{y:.1f}" for x, y in points[1:]]
        return " ".join(commands)

    def fmt(v):
        if v >= 1_000_000:
            return f"{v / 1_000_000:.1f}M"
        if v >= 1_000:
            return f"{v / 1_000:g}k"
        return str(v)

    svg = []
    add = svg.append
    add(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="title description">
<title id="title">Open-Source R Tools for Clinical Biostatistics</title>
<desc id="description">{description} R logo by The R Foundation, CC BY-SA 4.0, shown as a faint watermark.</desc>
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0%" stop-color="#090D1A"/>
    <stop offset="58%" stop-color="#10162A"/>
    <stop offset="100%" stop-color="#17112B"/>
  </linearGradient>
  <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
    <feGaussianBlur stdDeviation="5" result="blur"/>
    <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <clipPath id="chartClip"><rect x="{left}" y="{top}" width="{chart_w}" height="{chart_h}" rx="4"/></clipPath>
</defs>
<rect width="{W}" height="{H}" fill="url(#bg)"/>
<circle cx="1550" cy="80" r="330" fill="#FF4D8D" opacity=".035"/>
<circle cx="150" cy="1060" r="420" fill="#59D8FF" opacity=".025"/>

<text x="120" y="92" fill="#8FA3C7" font-family="Inter, Helvetica, Arial, sans-serif"
      font-size="20" font-weight="700" letter-spacing="3">CRAN PACKAGE DOWNLOADS · {start_date.year}—{end_date.year}</text>
<text x="120" y="172" fill="#F5F7FF" font-family="Inter, Helvetica, Arial, sans-serif"
      font-size="48" font-weight="800">Open-Source R Tools for Clinical Biostatistics</text>
<text x="120" y="224" fill="#A9B5D0" font-family="Inter, Helvetica, Arial, sans-serif"
      font-size="23">{measure} recorded downloads for seven contributed R packages</text>

<rect x="1398" y="126" width="282" height="98" rx="22" fill="#FFFFFF" opacity=".055"/>
<text x="1425" y="161" fill="#9DADCB" font-family="Inter, Helvetica, Arial, sans-serif"
      font-size="16" font-weight="700" letter-spacing="1.5">{total_label}</text>
<text x="1425" y="203" fill="#FFFFFF" font-family="Inter, Helvetica, Arial, sans-serif"
      font-size="39" font-weight="800">{current_total:,}</text>
''')

    # Main chart grid and labels.
    for value in range(0, max_y + 1, y_step):
        y = y_value(value)
        add(f'<line x1="{left}" y1="{y:.1f}" x2="{left + chart_w}" y2="{y:.1f}" stroke="#8391B2" stroke-opacity=".13"/>')
        add(f'<text x="{left - 22}" y="{y + 6:.1f}" text-anchor="end" fill="#8290AD" font-family="Inter, Helvetica, Arial, sans-serif" font-size="16">{fmt(value)}</text>')

    year_interval = max(2, 2 * math.ceil((end_date.year - start_date.year) / 16))
    for year in range(start_date.year + 1, end_date.year + 1):
        d = date(year, 1, 1)
        if d < start_date or d > end_date:
            continue
        x = x_date(d)
        if (year - start_date.year) % year_interval == 0:
            add(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + chart_h}" stroke="#8391B2" stroke-opacity=".07"/>')
            add(f'<text x="{x:.1f}" y="{top + chart_h + 39}" text-anchor="middle" fill="#8290AD" font-family="Inter, Helvetica, Arial, sans-serif" font-size="16">{year}</text>')

    add(f'<text x="65" y="{top + chart_h / 2}" transform="rotate(-90 65 {top + chart_h / 2})" text-anchor="middle" fill="#8290AD" font-family="Inter, Helvetica, Arial, sans-serif" font-size="17" font-weight="750" letter-spacing="1.5">{measure.upper()} DOWNLOADS</text>')

    # Official R logo watermark, embedded so the SVG remains self-contained.
    logo_w = 720
    logo_h = logo_w * 2976 / 3840
    logo_x = left + (chart_w - logo_w) / 2
    logo_y = top + (chart_h - logo_h) / 2 + 5
    add(f'''<image href="{r_logo_uri}" x="{logo_x:.1f}" y="{logo_y:.1f}"
      width="{logo_w:.1f}" height="{logo_h:.1f}" opacity=".045"
      preserveAspectRatio="xMidYMid meet" clip-path="url(#chartClip)"/>''')

    for package, color in reversed(packages):
        width = 5 if package in ("joineRML", "joineR") else 3.5
        opacity = 1 if package in ("joineRML", "joineR") else .9
        values = series[package]
        if partial:
            add(f'<path d="{path_for(values[-2:], dates[-2:])}" fill="none" stroke="{color}" stroke-width="{width}" stroke-dasharray="3 3" stroke-linecap="round" opacity="{opacity}" clip-path="url(#chartClip)"/>')
            values, point_dates = values[:-1], dates[:-1]
        else:
            point_dates = dates
        add(f'<path d="{path_for(values, point_dates)}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" opacity="{opacity}" clip-path="url(#chartClip)"/>')

    # Direct labels and current values.
    ranked = sorted(packages, key=lambda item: totals[item[0]], reverse=True)
    label_y = top - 17
    label_gap = 47
    for i, (package, color) in enumerate(ranked):
        value = totals[package]
        endpoint_y = y_value(value)
        last_position = top + chart_h + 64 - label_gap * (len(ranked) - i - 1)
        label_y = min(max(endpoint_y - 15, label_y + label_gap), last_position)
        elbow_x = left + chart_w + 25
        if partial:
            add(f'<circle cx="{left + chart_w}" cy="{endpoint_y:.1f}" r="5.5" fill="#111728" stroke="{color}" stroke-width="2.5"/>')
        else:
            add(f'<circle cx="{left + chart_w}" cy="{endpoint_y:.1f}" r="5.5" fill="{color}" filter="url(#glow)"/>')
        add(f'<path d="M {left + chart_w + 7},{endpoint_y:.1f} L {elbow_x},{endpoint_y:.1f} L {label_x - 17},{label_y - 7}" fill="none" stroke="{color}" stroke-width="1.4" stroke-opacity=".65"/>')
        add(f'<text x="{label_x}" y="{label_y - 8:.1f}" fill="{color}" font-family="Inter, Helvetica, Arial, sans-serif" font-size="17" font-weight="800">{esc(package)}</text>')
        add(f'<text x="{label_x}" y="{label_y + 14:.1f}" fill="#D8DEEF" font-family="Inter, Helvetica, Arial, sans-serif" font-size="15" font-weight="650">{value:,}</text>')

    add(f'''<text x="120" y="1016" fill="#8391AE" font-family="Inter, Helvetica, Arial, sans-serif" font-size="15">
Source: CRANlogs · Recorded downloads from {format_date(start_date)} to {format_date(end_date)}{partial_note}
</text>
</svg>''')

    return "\n".join(svg)


def write_summary(filename, intro, column_title, totals):
    summary = [
        intro,
        "",
        "<details>",
        "<summary>Download counts by package</summary>",
        "",
        f"| Package | {column_title} |",
        "|:--------|---------------------:|",
    ]
    ranked = sorted(totals, key=totals.get, reverse=True)
    summary.extend(f"| {package} | {totals[package]:,} |" for package in ranked)
    summary.extend([f"| **Total** | **{sum(totals.values()):,}** |", "", "</details>", ""])
    (ROOT / filename).write_text("\n".join(summary), encoding="utf-8")


(CHART_DIR / "chart.svg").write_text(render_chart(cumulative, dates, measure="Cumulative"), encoding="utf-8")
(CHART_DIR / "monthly-chart.svg").write_text(render_chart(monthly, dates[1:], measure="Monthly"), encoding="utf-8")

current_total = sum(cumulative_totals.values())
cumulative_intro = (
    f"**{current_total:,} downloads** recorded by [CRANlogs](https://cranlogs.r-pkg.org/) across seven packages from "
    f"{format_date(start_date)} to {format_date(end_date)}. Counts cover the RStudio CRAN mirror."
)
write_summary("_download-counts.qmd", cumulative_intro, "Cumulative downloads", cumulative_totals)

latest_total = sum(monthly_totals.values())
period = f"in {month_name}"
if partial_month:
    period = f"from {format_date(end_date.replace(day=1))} to {format_date(end_date)}"
monthly_intro = (
    f"**{latest_total:,} downloads** across seven packages {period}, "
    "the latest month reported by [CRANlogs](https://cranlogs.r-pkg.org/)."
)
if partial_month:
    monthly_intro += " Dashed segments mark the partial month."
write_summary("_monthly-download-counts.qmd", monthly_intro, "Downloads in the latest month", monthly_totals)
print(f"{current_total:,} cumulative downloads through {format_date(end_date)}; {latest_total:,} in the latest month")
