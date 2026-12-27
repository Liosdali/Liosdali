#!/usr/bin/env python3
"""Draw the animated project cards and the contribution activity panel."""

import json
import math
import os
import subprocess
import sys
from html import escape
from pathlib import Path

from koi_pond import fetch_calendar

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONT = "'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif"

ACTIVITY_QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  totalCommitContributions totalPullRequestContributions totalIssueContributions
  totalRepositoryContributions
  commitContributionsByRepository(maxRepositories: 25) {
    repository { name isPrivate } contributions { totalCount } } } } }"""


def document(width, height, label, style, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{escape(label)}">
<style>
text {{ font-family: {FONT}; fill: #cbd5e1; }}
{style}
@media (prefers-reduced-motion: reduce) {{
  * {{ animation: none !important; }}
  .motion {{ display: none; }}
}}
</style>
{body}
</svg>
"""


# Each scene fills the 440x96 strip at the top of a card.
def slicing_scene(color):
    layers = []
    for index in range(12):
        half = round(34 + 16 * math.sin(index / 11 * math.pi * 1.7))
        layers.append(f'<rect class="layer" x="{220 - half}" y="{82 - index * 6}" width="{half * 2}" height="4" '
                      f'fill="{color}" style="animation-delay:{index * 0.25:.2f}s"/>')
    style = (".layer { animation: build 5s ease-out infinite both; }\n"
             "@keyframes build { 0% { opacity: 0; } 6%, 85% { opacity: 1; } 100% { opacity: 0; } }\n"
             ".laser { animation: scan 2s ease-in-out infinite alternate; }\n"
             "@keyframes scan { to { transform: translateY(-68px); } }")
    return style, "".join(layers) + '<rect class="laser motion" x="130" y="86" width="180" height="2" fill="#fff"/>'


def bars_scene(color):
    heights = [26, 38, 32, 50, 44, 62, 54, 70, 60, 76]
    bars = "".join(
        f'<rect class="rise" x="{75 + index * 30}" y="{90 - height}" width="18" height="{height}" rx="3" '
        f'fill="{color}" opacity=".75" style="animation-delay:-{index * 0.3:.1f}s"/>'
        for index, height in enumerate(heights)
    )
    points = " ".join(f"{84 + index * 30},{82 - height}" for index, height in enumerate(heights))
    style = (".rise { transform-origin: 0 90px; animation: rise 3s ease-in-out infinite; }\n"
             "@keyframes rise { 50% { transform: scaleY(.6); } }\n"
             ".trend { stroke-dasharray: 400; animation: draw 4s linear infinite; }\n"
             "@keyframes draw { from { stroke-dashoffset: 400; } 70%, to { stroke-dashoffset: 0; } }")
    return style, bars + f'<polyline class="trend" points="{points}" fill="none" stroke="#fff" stroke-width="2"/>'


def radar_scene(color):
    grid = "".join(f'<circle cx="220" cy="50" r="{r}" fill="none" stroke="{color}" opacity=".4"/>'
                   for r in (16, 30, 44))
    cross = f'<path d="M110 50h220M220 4v92" stroke="{color}" opacity=".25"/>'
    sweep = (f'<g class="sweep"><path d="M220 50L264 50A44 44 0 0 0 251 19Z" fill="{color}" opacity=".35"/>'
             f'<line x1="220" y1="50" x2="264" y2="50" stroke="{color}" stroke-width="2"/></g>')
    blips = "".join(f'<circle class="blip" cx="{x}" cy="{y}" r="3.5" fill="#fde047" '
                    f'style="animation-delay:{delay}s"/>'
                    for x, y, delay in [(245, 32, 3.4), (196, 66, 1.5), (204, 30, 2.5)])
    style = (".sweep { transform-origin: 220px 50px; animation: spin 4s linear infinite; }\n"
             "@keyframes spin { to { transform: rotate(360deg); } }\n"
             ".blip { animation: blip 4s linear infinite both; }\n"
             "@keyframes blip { 0% { opacity: 1; } 50%, 100% { opacity: 0; } }")
    return style, grid + cross + sweep + blips


def horizon_scene(color):
    rays = "".join(f'<line x1="220" y1="46" x2="{x}" y2="96" stroke="{color}" opacity=".45"/>'
                   for x in range(-200, 661, 72))
    ground = "".join(f'<line class="ground" x1="0" y1="46" x2="440" y2="46" stroke="{color}" '
                     f'style="animation-delay:-{index * 0.5}s"/>' for index in range(6))
    hover = ('<g class="hover"><path d="M188 36h20M232 36h20M208 36l12 9 12-9" fill="none" '
             'stroke="#fff" stroke-width="3"/></g>')
    style = (".ground { animation: approach 3s cubic-bezier(.5, 0, 1, 1) infinite; }\n"
             "@keyframes approach { from { transform: translateY(0); opacity: .1; } "
             "to { transform: translateY(50px); opacity: 1; } }\n"
             ".hover { animation: hover 2.6s ease-in-out infinite alternate; }\n"
             "@keyframes hover { from { transform: translate(-6px, -5px) rotate(0deg); } "
             "to { transform: translate(6px, 7px); } }")
    return style, rays + ground + hover


def curve_scene(color):
    pixel = "".join(f'<rect class="pixel" x="{x}" y="{y}" width="9" height="9" fill="{color}" '
                    f'style="animation-delay:{index * 0.12:.2f}s"/>'
                    for index, (x, y) in enumerate([(60, 70), (70, 60), (70, 50), (80, 40), (90, 30),
                                                    (100, 30), (110, 20), (120, 20)]))
    path = "M160 72C200 -4 250 -4 290 48S350 96 390 24"
    handles = ('<path d="M160 72L200 -4M290 48L250 -4M290 48L330 100M390 24L350 96" '
               'stroke="#94a3b8" stroke-dasharray="3 4" fill="none" opacity=".6"/>')
    anchors = "".join(f'<rect x="{x - 4}" y="{y - 4}" width="8" height="8" fill="#0f172a" stroke="#fff"/>'
                      for x, y in [(160, 72), (290, 48), (390, 24)])
    style = (".pixel { animation: fade 4s ease-in-out infinite both; }\n"
             "@keyframes fade { 0%, 100% { opacity: .2; } 40% { opacity: 1; } }\n"
             ".curve { stroke-dasharray: 1000; animation: trace 4s ease-in-out infinite; }\n"
             "@keyframes trace { from { stroke-dashoffset: 1000; } 65%, to { stroke-dashoffset: 0; } }")
    return style, (pixel + handles + f'<path class="curve" pathLength="1000" d="{path}" fill="none" '
                   f'stroke="{color}" stroke-width="3"/>' + anchors)


def network_scene(color):
    nodes = [(80, 50), (160, 22), (160, 76), (240, 50), (320, 22), (320, 76), (390, 50)]
    edges = [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (3, 5), (4, 6), (5, 6)]
    parts = []
    for index, (a, b) in enumerate(edges):
        (x1, y1), (x2, y2) = nodes[a], nodes[b]
        parts.append(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" opacity=".35" stroke-width="2"/>'
                     f'<circle class="motion" r="3.5" fill="#fff"><animateMotion path="M{x1} {y1}L{x2} {y2}" '
                     f'dur="1.8s" begin="-{index * 0.23:.2f}s" repeatCount="indefinite"/></circle>')
    parts += [f'<circle class="node" cx="{x}" cy="{y}" r="9" fill="#0f172a" stroke="{color}" '
              f'stroke-width="3" style="animation-delay:-{index * 0.35:.2f}s"/>'
              for index, (x, y) in enumerate(nodes)]
    style = (".node { animation: pulse 2.4s ease-in-out infinite; }\n"
             "@keyframes pulse { 50% { stroke-width: 6; } }")
    return style, "".join(parts)


# file name, title, two description lines, technology, language color, accent, scene
CARDS = [
    ("hephaistos", "Hephaistos", "Resin 3D-printing slicer: repair, orient,",
     "hollow, support and slice to printer files.", "Python · Resin printing", "#3572a5", "#f472b6",
     slicing_scene),
    ("loan", "Loan Management API", "REST API for customer registration and",
     "automated loan evaluation.", "Java 21 · Spring Boot · PostgreSQL · Docker", "#b07219", "#38bdf8",
     bars_scene),
    ("tank", "Tank Simulation", "Multiplayer armored-vehicle simulation with",
     "crew roles and server-authoritative weapons.", "Unreal Engine 5 · C++", "#f34b7d", "#a78bfa",
     radar_scene),
    ("helicopter", "Helicopter Simulator", "A virtual-reality helicopter simulation",
     "built for VR headsets.", "Unity · C# · VR", "#178600", "#34d399", horizon_scene),
    ("vektora", "Vektora", "Desktop app that turns flat PNG icons into",
     "real SVG vector paths, processed locally.", "Java · JavaFX", "#b07219", "#fbbf24", curve_scene),
    ("agents", "AI Agent Skills", "Installable kits for AI-agent projects:",
     "structure guides, rules and checks.", "Python · Shell", "#3572a5", "#fb7185", network_scene),
]


def card(title, first, second, technology, language, accent, scene):
    scene_style, scene_body = scene(accent)
    border = 'x="2" y="2" width="436" height="216" rx="16" fill="none"'
    style = (scene_style
             + "\n.glint { stroke-dasharray: 140 860; animation: orbit 5s linear infinite; }\n"
               "@keyframes orbit { to { stroke-dashoffset: -1000; } }")
    body = (
        '<defs><clipPath id="strip"><path d="M2 18Q2 2 18 2H422Q438 2 438 18V96H2Z"/></clipPath></defs>'
        '<rect x="2" y="2" width="436" height="216" rx="16" fill="#0f172a"/>'
        f'<g clip-path="url(#strip)"><rect width="440" height="96" fill="{accent}" opacity=".08"/>{scene_body}</g>'
        f'<rect x="2" y="96" width="436" height="1" fill="{accent}" opacity=".5"/>'
        f'<rect {border} stroke="{accent}" stroke-width="2" opacity=".55"/>'
        f'<rect class="glint motion" {border} stroke="#fff" stroke-width="2" pathLength="1000"/>'
        f'<text x="24" y="128" style="font-size:21px;font-weight:700;fill:{accent}">{escape(title)}</text>'
        f'<text x="24" y="155" style="font-size:15px">{escape(first)}</text>'
        f'<text x="24" y="175" style="font-size:15px">{escape(second)}</text>'
        f'<circle cx="30" cy="197" r="5" fill="{language}"/>'
        f'<text x="42" y="202" style="font-size:13px;fill:#94a3b8">{escape(technology)}</text>'
    )
    return document(440, 220, f"{title}: {first} {second}", style, body)


def monthly_totals(calendar):
    """Return the last twelve (YYYY-MM, count) pairs of the calendar."""
    totals = {}
    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            month = day["date"][:7]
            totals[month] = totals.get(month, 0) + day["contributionCount"]
    return sorted(totals.items())[-12:]


def top_repositories(activity, limit=5):
    """Return (name, commits) for the busiest public repositories; private names never appear."""
    public = [(item["repository"]["name"], item["contributions"]["totalCount"])
              for item in activity["commitContributionsByRepository"]
              if not item["repository"]["isPrivate"]]
    return sorted(public, key=lambda item: (-item[1], item[0]))[:limit]


def activity_panel(calendar, activity):
    month_names = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    colors = ["#2dd4bf", "#38bdf8", "#a78bfa", "#f472b6", "#fbbf24"]
    total = calendar["totalContributions"]
    body = [
        '<rect width="900" height="320" rx="18" fill="#0b1026"/>',
        '<text x="30" y="30" style="font-size:16px;font-weight:700;fill:#e0f2fe">'
        "Contribution activity in the last year</text>",
    ]
    tiles = [("contributions", total), ("commits", activity["totalCommitContributions"]),
             ("pull requests", activity["totalPullRequestContributions"]),
             ("new repositories", activity["totalRepositoryContributions"])]
    hidden = total - activity["totalIssueContributions"] - sum(count for _, count in tiles[1:])
    if hidden > 0:
        body.append('<text x="870" y="30" text-anchor="end" style="font-size:12px;fill:#94a3b8">'
                    f"{hidden:,} private or other contributions are only in the totals</text>")
    for index, (label, count) in enumerate(tiles):
        x, color = 30 + index * 213, colors[index]
        body.append(f'<rect x="{x}" y="46" width="201" height="62" rx="12" fill="#111c38" stroke="{color}"/>'
                    f'<text x="{x + 100}" y="76" text-anchor="middle" style="font-size:26px;font-weight:700;'
                    f'fill:{color}">{count:,}</text>'
                    f'<text x="{x + 100}" y="97" text-anchor="middle" style="font-size:13px">{label}</text>')

    months = monthly_totals(calendar)
    highest = max(count for _, count in months) or 1
    tops = []
    body.append('<text x="30" y="135" style="font-weight:700;fill:#e0f2fe">Monthly contributions</text>')
    for index, (month, count) in enumerate(months):
        x, height = 32 + index * 41, max(3, round(115 * count / highest))
        top, delay = 290 - height, index * 0.08
        tops.append((x + 13, top))
        body.append(
            f'<rect x="{x}" y="{top}" width="26" height="{height}" rx="4" fill="url(#bar)">'
            f'<animate attributeName="height" from="0" to="{height}" dur="{1 + delay:.2f}s" fill="freeze"/>'
            f'<animate attributeName="y" from="290" to="{top}" dur="{1 + delay:.2f}s" fill="freeze"/></rect>'
            f'<text x="{x + 13}" y="{top - 8}" text-anchor="middle" style="font-size:11px">{count}</text>'
            f'<text x="{x + 13}" y="308" text-anchor="middle" style="font-size:11px;fill:#94a3b8">'
            f"{month_names[int(month[5:]) - 1]}</text>"
        )
    path = "M" + "L".join(f"{x} {y}" for x, y in tops)
    body.append(f'<path d="{path}" fill="none" stroke="#fde047" stroke-width="1.5" opacity=".6"/>'
                f'<circle class="motion" r="5" fill="#fde047"><animateMotion path="{path}" dur="6s" '
                'repeatCount="indefinite"/></circle>')

    repositories = top_repositories(activity)
    most = repositories[0][1] if repositories else 1
    body.append('<text x="570" y="135" style="font-weight:700;fill:#e0f2fe">Most active public repositories</text>')
    for index, (name, count) in enumerate(repositories):
        y, width = 158 + index * 32, max(6, round(300 * count / most))
        short = name if len(name) <= 30 else name[:29] + "…"
        body.append(
            f'<text x="570" y="{y}" style="font-size:13px">{escape(short)}</text>'
            f'<text x="870" y="{y}" text-anchor="end" style="font-size:13px;fill:{colors[index]}">{count}</text>'
            f'<rect x="570" y="{y + 6}" width="{width}" height="6" rx="3" fill="{colors[index]}">'
            f'<animate attributeName="width" from="0" to="{width}" dur="{1.2 + index * 0.2:.1f}s" fill="freeze"/>'
            "</rect>"
        )
    body.insert(0, '<defs><linearGradient id="bar" x1="0" y1="0" x2="0" y2="1">'
                   '<stop offset="0" stop-color="#f472b6"/><stop offset="1" stop-color="#38bdf8"/>'
                   "</linearGradient></defs>")
    label = "Contribution activity in the last year: " + ", ".join(
        f"{count} {name}" for name, count in tiles)
    return document(900, 320, label, "", "".join(body))


def fetch_activity(login):
    reply = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={ACTIVITY_QUERY}", "-f", f"login={login}"],
        check=True, capture_output=True, text=True,
    )
    return json.loads(reply.stdout)["data"]["user"]["contributionsCollection"]


def main():
    login = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GITHUB_REPOSITORY_OWNER", "Liosdali")
    for name, *details in CARDS:
        (ASSETS / f"card-{name}.svg").write_text(card(*details), encoding="utf-8")
    panel = activity_panel(fetch_calendar(login), fetch_activity(login))
    (ASSETS / "activity.svg").write_text(panel, encoding="utf-8")


if __name__ == "__main__":
    main()
