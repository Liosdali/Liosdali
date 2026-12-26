#!/usr/bin/env python3
"""Draw the last year of GitHub contributions as an animated pixel-art koi pond."""

import json
import os
import subprocess
import sys
from pathlib import Path

WIDTH, HEIGHT = 900, 320
CELL, PITCH, GRID_TOP = 14, 16, 96
OUTPUT = Path(__file__).resolve().parent.parent / "assets" / "koi-pond.svg"

LEVELS = {
    "NONE": "#15476b",
    "FIRST_QUARTILE": "#2dd4bf",
    "SECOND_QUARTILE": "#a3e635",
    "THIRD_QUARTILE": "#fbbf24",
    "FOURTH_QUARTILE": "#f472b6",
}

# B = body, P = patch, F = fin, E = eye
BODY = [
    ".......FF...........",
    "......FFF...........",
    "....BBPPBBBBPPBBB...",
    "..BBPPPPBBBBPPPBEB..",
    "BBBBPPPBBBPPBBBBBBB.",
    "BBBBBBBPPPPBBBBBBBB.",
    "..BBBBBPPPBBBBBBEB..",
    "....BBBBPPBBBBBBB...",
    "......FFF...........",
    ".......FF...........",
]
TAIL = ["FF..", "FFF.", ".FFF", ".FFF", "FFF.", "FF.."]

LILY = [
    "...GGGG...",
    ".GGGGGGGG.",
    "GGGGWGGGGG",
    "GGGWYWGG..",
    ".GGGWGGGG.",
    "...GGGG...",
]

# direction: 1 swims right, -1 swims left
KOI = [
    {"x": 120, "y": 46, "size": 4, "dir": 1, "time": 19,
     "colors": {"B": "#f8fafc", "P": "#ef4444", "F": "#fca5a5", "E": "#0f172a"}},
    {"x": 560, "y": 132, "size": 4, "dir": -1, "time": 27,
     "colors": {"B": "#fbbf24", "P": "#f97316", "F": "#fde68a", "E": "#0f172a"}},
    {"x": 330, "y": 224, "size": 5, "dir": 1, "time": 33,
     "colors": {"B": "#7dd3fc", "P": "#fb923c", "F": "#e0f2fe", "E": "#0f172a"}},
]

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays {
    date weekday contributionCount contributionLevel } } } } } }"""


def fetch_calendar(login):
    reply = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={login}"],
        check=True, capture_output=True, text=True,
    )
    user = json.loads(reply.stdout)["data"]["user"]
    return user["contributionsCollection"]["contributionCalendar"]


def streaks(counts):
    """Return (current, longest). An empty last day does not break the current streak."""
    longest = run = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(longest, run)
    finished = counts[:-1] if counts and not counts[-1] else counts
    current = 0
    for count in reversed(finished):
        if not count:
            break
        current += 1
    return current, longest


def pixels(rows, size, colors, dx=0, dy=0):
    paths = {}
    for row, line in enumerate(rows):
        for col, key in enumerate(line):
            if key in colors:
                x, y = (col + dx) * size, (row + dy) * size
                paths.setdefault(colors[key], []).append(f"M{x} {y}h{size}v{size}h-{size}z")
    return "".join(f'<path fill="{color}" d="{"".join(d)}"/>' for color, d in paths.items())


def koi(index, fish):
    size, colors = fish["size"], fish["colors"]
    sprite = (
        pixels(BODY, size, colors, dx=4)
        + f'<g class="tail-a">{pixels(TAIL, size, colors, dy=1)}</g>'
        + f'<g class="tail-b">{pixels(TAIL, size, colors, dy=3)}</g>'
    )
    if fish["dir"] < 0:
        sprite = f'<g transform="translate({24 * size} 0) scale(-1 1)">{sprite}</g>'
    before, after = -fish["x"] - 24 * size, WIDTH - fish["x"]
    start, end = (before, after) if fish["dir"] > 0 else (after, before)
    # A negative delay makes the first frame match the resting position.
    delay = -fish["time"] * (0 - start) / (end - start)
    style = (
        f"@keyframes swim{index} {{ from {{ transform: translateX({start}px); }} "
        f"to {{ transform: translateX({end}px); }} }} "
        f".swim{index} {{ animation: swim{index} {fish['time']}s linear {delay:.2f}s infinite; }}"
    )
    group = (
        f'<g transform="translate({fish["x"]} {fish["y"]})" opacity="0.94">'
        f'<g class="swim{index}"><g class="bob">{sprite}</g></g></g>'
    )
    return style, group


def render(calendar):
    weeks = calendar["weeks"]
    days = [day for week in weeks for day in week["contributionDays"]]
    current, longest = streaks([day["contributionCount"] for day in days])
    total = calendar["totalContributions"]
    summary = (f"{total:,} contributions in the last year  |  "
               f"current streak: {current} days  |  longest: {longest} days")

    left = (WIDTH - (len(weeks) * PITCH - (PITCH - CELL))) // 2
    cells = []
    for column, week in enumerate(weeks):
        for day in week["contributionDays"]:
            level = day["contributionLevel"]
            x, y = left + column * PITCH, GRID_TOP + day["weekday"] * PITCH
            extra = ' opacity="0.55"'
            if level != "NONE":
                delay = -(((len(weeks) - column) * 0.08 + day["weekday"] * 0.05) % 4)
                extra = f' class="glow" style="animation-delay:{delay:.2f}s"'
            cells.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" '
                         f'fill="{LEVELS[level]}"{extra}/>')

    lily_colors = {"G": "#22c55e", "W": "#fbcfe8", "Y": "#fde047"}
    lilies = "".join(
        f'<g transform="translate({x} {y})"><g class="bob" style="animation-delay:-{delay}s">'
        f"{pixels(LILY, 4, lily_colors)}</g></g>"
        for x, y, delay in [(815, 48, 0), (60, 236, 1), (760, 250, 2)]
    )
    ripples = "".join(
        f'<circle class="ripple" cx="{x}" cy="{y}" r="2" fill="none" stroke="#7dd3fc" stroke-width="2">'
        f'<animate attributeName="r" values="2;26" dur="4s" begin="{begin}s" repeatCount="indefinite"/>'
        f'<animate attributeName="stroke-opacity" values=".8;0" dur="4s" begin="{begin}s" repeatCount="indefinite"/>'
        "</circle>"
        for x, y, begin in [(210, 250, 0), (680, 68, 1.3), (520, 262, 2.6)]
    )
    legend = "".join(
        f'<rect x="{398 + i * 18}" y="290" width="12" height="12" rx="2" fill="{color}"/>'
        for i, color in enumerate(LEVELS.values())
    )
    styles, fish = zip(*(koi(index, item) for index, item in enumerate(KOI)))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{summary.replace('|', ',')}">
<style>
text {{ font-family: 'Cascadia Mono', Consolas, 'Ubuntu Mono', monospace; fill: #e0f2fe; font-size: 14px; text-anchor: middle; }}
.glow {{ animation: glow 4s ease-in-out infinite; }}
.bob {{ animation: bob 2.4s steps(4) infinite alternate; }}
.tail-a {{ animation: flip .8s steps(1) infinite; }}
.tail-b {{ animation: flip .8s steps(1) -.4s infinite; }}
@keyframes glow {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: .55; }} }}
@keyframes bob {{ from {{ transform: translateY(-3px); }} to {{ transform: translateY(3px); }} }}
@keyframes flip {{ 0% {{ opacity: 1; }} 50% {{ opacity: 0; }} }}
{chr(10).join(styles)}
@media (prefers-reduced-motion: reduce) {{
  * {{ animation: none !important; }}
  .tail-b, .ripple {{ display: none; }}
}}
</style>
<defs><linearGradient id="water" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#0b1026"/><stop offset=".55" stop-color="#0c3457"/><stop offset="1" stop-color="#1e1b4b"/>
</linearGradient></defs>
<rect width="{WIDTH}" height="{HEIGHT}" rx="18" fill="url(#water)"/>
{ripples}
<text x="{WIDTH // 2}" y="30">{summary}</text>
{"".join(cells)}
{lilies}
{"".join(fish)}
<text x="370" y="301">Less</text>{legend}<text x="510" y="301">More</text>
</svg>
"""


def main():
    login = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GITHUB_REPOSITORY_OWNER", "Liosdali")
    OUTPUT.write_text(render(fetch_calendar(login)), encoding="utf-8")


if __name__ == "__main__":
    main()
