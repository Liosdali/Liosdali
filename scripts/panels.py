#!/usr/bin/env python3
"""Generate the optional profile panels into assets/panels (see PANELS.md)."""

import json
import math
import os
import subprocess
import sys
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path

from koi_pond import LEVELS, fetch_calendar, pixels, streaks

WIDTH, HEIGHT = 900, 320
CELL, PITCH = 14, 16
OUTPUT = Path(__file__).resolve().parent.parent / "assets" / "panels"

FEATURED = {
    "Hephaistos": "Hephaistos",
    "loan-managment-system": "Loan API",
    "Tank_Simulation-C-": "Tank Simulation",
    "HelicopterSimulator": "Helicopter Simulator",
    "vektora": "Vektora",
    "WorkFlowSkill": "AI Agent Skills",
}

REPOSITORY_QUERY = """query($login: String!) { user(login: $login) { repositories(
  first: 100, ownerAffiliations: [OWNER], privacy: PUBLIC, isFork: false) {
  nodes { name createdAt primaryLanguage { name color } } } } }"""


def number(value):
    return f"{value:.4f}".rstrip("0").rstrip(".")


def frame(label, body, style="", background=("#0b1026", "#0c3457")):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{escape(label)}">
<style>
text {{ font-family: 'Cascadia Mono', Consolas, 'Ubuntu Mono', monospace; fill: #e0f2fe; font-size: 14px; text-anchor: middle; }}
.flip-a {{ animation: flip .4s steps(1) infinite; }}
.flip-b {{ animation: flip .4s steps(1) -.2s infinite; }}
.twinkle {{ animation: twinkle 4s ease-in-out infinite; }}
@keyframes flip {{ 0% {{ opacity: 1; }} 50% {{ opacity: 0; }} }}
@keyframes twinkle {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: .25; }} }}
{style}
@media (prefers-reduced-motion: reduce) {{
  * {{ animation: none !important; }}
  .flip-b, .motion {{ display: none; }}
}}
</style>
<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="{background[0]}"/><stop offset="1" stop-color="{background[1]}"/>
</linearGradient><clipPath id="panel"><rect width="{WIDTH}" height="{HEIGHT}" rx="18"/></clipPath></defs>
<g clip-path="url(#panel)">
<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#bg)"/>
{body}
</g>
</svg>
"""


def title(text):
    return f'<text x="{WIDTH // 2}" y="30">{escape(text)}</text>'


def stars(count, height):
    return "".join(
        f'<rect class="twinkle" x="{(i * 137) % 890 + 5}" y="{(i * 71) % height + 40}" width="2" height="2" '
        f'fill="#fff" style="animation-delay:-{(i % 9) * 0.45:.2f}s"/>'
        for i in range(count)
    )


def left_edge(columns):
    return (WIDTH - (columns * PITCH - (PITCH - CELL))) // 2


def cells(weeks, top):
    """Yield (column, row, x, y, level) for every day of the calendar."""
    left = left_edge(len(weeks))
    for column, week in enumerate(weeks):
        for day in week["contributionDays"]:
            row = day["weekday"]
            yield column, row, left + column * PITCH, top + row * PITCH, day["contributionLevel"]


def square(x, y, color, extra="", children=""):
    return (f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{color}" {extra}>'
            f"{children}</rect>")


def weekly_totals(weeks):
    return [sum(day["contributionCount"] for day in week["contributionDays"]) for week in weeks]


def tier(total, highest):
    if not total:
        return LEVELS["NONE"]
    names = ["FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    return LEVELS[names[min(3, math.ceil(4 * total / highest) - 1)]]


def scaled(total, highest, size):
    return size * math.sqrt(total / highest) if total else 0


def discrete(attribute, values, times, duration):
    return (f'<animate attributeName="{attribute}" values="{";".join(map(str, values))}" '
            f'keyTimes="{";".join(map(number, times))}" calcMode="discrete" dur="{number(duration)}s" '
            'repeatCount="indefinite"/>')


def smooth(attribute, values, times, duration):
    return (f'<animate attributeName="{attribute}" values="{";".join(map(str, values))}" '
            f'keyTimes="{";".join(map(number, times))}" dur="{number(duration)}s" repeatCount="indefinite"/>')


def tank(calendar, summary):
    weeks = calendar["weeks"]
    flight, speed, end, muzzle = 0.6, 55, 960, 232
    board, targets = [], {}
    for column, _, x, y, level in cells(weeks, 52):
        board.append(square(x, y, LEVELS["NONE"], 'opacity="0.45"'))
        if level != "NONE":
            targets.setdefault(column, []).append((x, y, level))

    # Start just before the first active week so the tank does not idle through empty ones.
    first = min((hits[0][0] for hits in targets.values()), default=0)
    start = max(-60, first - 100)
    duration = (end - start) / speed

    shots = []
    for hits in targets.values():
        center = hits[0][0] + CELL // 2
        highest = min(y for _, y, _ in hits)
        fired = duration * (center - start) / (end - start)
        shots.append(
            f'<rect class="motion" x="{center - 2}" y="{muzzle}" width="4" height="9" fill="#fde047" opacity="0">'
            + discrete("opacity", [0, 1, 0], [0, fired / duration, (fired + flight) / duration], duration)
            + smooth("y", [muzzle, muzzle, highest, highest],
                     [0, fired / duration, (fired + flight) / duration, 1], duration)
            + "</rect>"
        )
        for x, y, level in hits:
            reach = (muzzle - y - CELL / 2) / (muzzle - highest - CELL / 2)
            hit = (fired + flight * min(1, reach)) / duration
            board.append(square(x, y, LEVELS[level], children=discrete("opacity", [1, 0.12], [0, hit], duration)))
            shots.append(
                f'<circle class="motion" cx="{center}" cy="{y + CELL // 2}" r="0" fill="#fb923c" opacity="0.85">'
                + smooth("r", [0, 0, 11, 0, 0],
                         [0, hit, hit + 0.15 / duration, hit + 0.45 / duration, 1], duration)
                + "</circle>"
            )

    size = 5
    hull = [
        "......BB........",
        "......BB........",
        "......BB........",
        "....TTTTTT......",
        "...TTTTTTTT.....",
        ".HHHHHHHHHHHHHH.",
        "HHHHHHHHHHHHHHHH",
        "KKKKKKKKKKKKKKKK",
        "KKKKKKKKKKKKKKKK",
        ".KKKKKKKKKKKKKK.",
    ]
    colors = {"B": "#94a3b8", "T": "#84cc16", "H": "#4d7c0f", "K": "#1c1917"}
    wheels = {"W": "#a8a29e"}
    sprite = (
        pixels(hull, size, colors)
        + f'<g class="flip-a">{pixels([".W..W..W..W..W.."], size, wheels, dy=8)}</g>'
        + f'<g class="flip-b">{pixels(["..W..W..W..W..W."], size, wheels, dy=8)}</g>'
    )
    offset = 35
    body = (
        title(summary) + stars(40, 150) + "".join(board) + "".join(shots)
        + '<rect y="282" width="900" height="38" fill="#3f2d20"/><rect y="282" width="900" height="4" fill="#65a30d"/>'
        + f'<g transform="translate({250 - offset} {muzzle})">'
        + f'<animateTransform class="motion" attributeName="transform" type="translate" '
          f'values="{start - offset} {muzzle};{end - offset} {muzzle}" dur="{number(duration)}s" '
          'repeatCount="indefinite"/>'
        + sprite + "</g>"
    )
    return frame(f"Tank shooting contribution cells. {summary}", body, background=("#111827", "#3b2f4a"))


def city(calendar, summary):
    weeks = calendar["weeks"]
    totals = weekly_totals(weeks)
    highest = max(totals) or 1
    left, ground = left_edge(len(weeks)), 272
    buildings = []
    for column, (week, total) in enumerate(zip(weeks, totals)):
        x = left + column * PITCH
        height = round(12 + scaled(total, highest, 170)) if total else 8
        top, color = ground - height, tier(total, highest)
        buildings.append(f'<rect x="{x}" y="{top}" width="14" height="{height}" fill="#1e293b"/>'
                         f'<rect x="{x}" y="{top}" width="14" height="3" fill="{color}"/>')
        active = sum(1 for day in week["contributionDays"] if day["contributionCount"])
        for index in range(min(active, 2 * ((height - 4) // 8))):
            buildings.append(
                f'<rect class="twinkle" x="{x + 3 + (index % 2) * 5}" y="{top + 7 + (index // 2) * 8}" '
                f'width="3" height="4" fill="#fde047" style="animation-delay:-{(column * 7 + index * 3) % 10 * 0.4:.1f}s"/>'
            )

    car = ["..CCCC..", ".CGGCGGC", "CCCCCCCC", ".K....K."]
    cars = "".join(
        f'<g transform="translate({x} {y})"><g class="{name}">'
        f'{pixels(car, 3, {"C": color, "G": "#bae6fd", "K": "#94a3b8"})}</g></g>'
        for name, x, y, color in [("car-a", 140, 280, "#f472b6"), ("car-b", 620, 300, "#2dd4bf")]
    )
    style = (
        ".car-a { animation: car-a 14s linear -2s infinite; }\n"
        ".car-b { animation: car-b 19s linear -7s infinite; }\n"
        "@keyframes car-a { from { transform: translateX(-180px); } to { transform: translateX(790px); } }\n"
        "@keyframes car-b { from { transform: translateX(300px); } to { transform: translateX(-660px); } }"
    )
    body = (
        title(summary) + stars(60, 120)
        + '<circle cx="840" cy="72" r="22" fill="#fef9c3"/><circle cx="850" cy="65" r="19" fill="#17153b"/>'
        + "".join(buildings)
        + f'<rect y="{ground}" width="900" height="48" fill="#0f172a"/>'
        + '<line x1="0" y1="296" x2="900" y2="296" stroke="#64748b" stroke-width="2" stroke-dasharray="14 12"/>'
        + cars
    )
    return frame(f"Pixel city built from weekly contributions. {summary}", body, style,
                 background=("#0b1026", "#4c1d95"))


def space(calendar, summary):
    radius = {"NONE": 1.3, "FIRST_QUARTILE": 3.5, "SECOND_QUARTILE": 4.8,
              "THIRD_QUARTILE": 6, "FOURTH_QUARTILE": 7.2}
    planets = []
    for column, row, x, y, level in cells(calendar["weeks"], 112):
        color = "#475569" if level == "NONE" else LEVELS[level]
        extra = ""
        if level != "NONE":
            extra = f' class="twinkle" style="animation-delay:-{(column * 0.11 + row * 0.3) % 4:.2f}s"'
        planets.append(f'<circle cx="{x + 7}" cy="{y + 7}" r="{radius[level]}" fill="{color}"{extra}/>')

    ship = [
        "...RR.......",
        "...RRR......",
        "..WWWWWW....",
        "..WWWWCCWW..",
        "..WWWWCCWWWW",
        "..WWWWWWWW..",
        "...RRR......",
        "...RR.......",
    ]
    colors = {"R": "#ef4444", "W": "#e2e8f0", "C": "#38bdf8"}
    flame_long = ["", "", "OO", "YY", "YY", "OO"]
    flame_short = ["", "", ".O", ".Y", ".Y", ".O"]
    flame = {"O": "#f97316", "Y": "#fde047"}
    sprite = (
        pixels(ship, 4, colors)
        + f'<g class="flip-a">{pixels(flame_long, 4, flame)}</g>'
        + f'<g class="flip-b">{pixels(flame_short, 4, flame)}</g>'
    )
    path = ";".join(
        f"{-70 + i * 26} {152 + round(58 * math.sin(i / 40 * 4 * math.pi))}" for i in range(41)
    )
    comets = "".join(
        f'<g transform="translate({x} {y})"><g class="comet" style="animation-delay:-{delay}s">'
        '<line x1="0" y1="0" x2="34" y2="-17" stroke="#bae6fd" stroke-width="2" opacity=".7"/>'
        '<circle r="3" fill="#fff"/></g></g>'
        for x, y, delay in [(420, 40, 0), (760, 30, 3), (960, 120, 5)]
    )
    style = (
        ".comet { animation: comet 7s linear infinite; }\n"
        "@keyframes comet { from { transform: translate(120px, -60px); } "
        "to { transform: translate(-560px, 280px); } }"
    )
    body = (
        stars(90, 270) + f'<g class="motion">{comets}</g>'
        + '<circle cx="815" cy="68" r="22" fill="#a78bfa"/>'
          '<ellipse cx="815" cy="68" rx="38" ry="9" fill="none" stroke="#fbcfe8" stroke-width="3" '
          'transform="rotate(-18 815 68)"/>'
        + '<circle cx="70" cy="265" r="30" fill="#0ea5e9"/><circle cx="60" cy="256" r="9" fill="#22c55e"/>'
        + title(summary) + "".join(planets)
        + '<g transform="translate(160 232)">'
        + f'<animateTransform class="motion" attributeName="transform" type="translate" values="{path}" '
          'dur="20s" begin="-6s" repeatCount="indefinite"/>'
        + sprite + "</g>"
    )
    return frame(f"Spaceship flying through contribution planets. {summary}", body, style,
                 background=("#020617", "#1e1b4b"))


def helicopter(calendar, summary):
    totals = weekly_totals(calendar["weeks"])
    highest = max(totals) or 1
    left = left_edge(len(totals))
    peaks = [(left + column * PITCH + 7, round(290 - scaled(total, highest, 130)))
             for column, total in enumerate(totals)]
    ridge = " ".join(f"{x},{y}" for x, y in [(0, 290), *peaks, (900, peaks[-1][1])])

    flight = []
    for index, (x, _) in enumerate(peaks):
        clearance = min(y for _, y in peaks[max(0, index - 4):index + 5])
        flight.append((x, clearance - 46))
    flight = [(-90, flight[0][1]), *flight, (970, flight[-1][1])]
    times = ";".join(number((x + 90) / 1060) for x, _ in flight)
    values = ";".join(f"{x - 44} {y}" for x, y in flight)

    hull = [
        "..................",
        "..........M.......",
        "T.......BBBBBB....",
        "TT.....BBBBBGGB...",
        ".TTTTTTBBBBBGGGB..",
        "........BBBBBBBB..",
        ".........S....S...",
        ".......SSSSSSSSSS.",
    ]
    colors = {"M": "#cbd5e1", "T": "#f97316", "B": "#fbbf24", "G": "#7dd3fc", "S": "#e2e8f0"}
    rotor = {"R": "#f8fafc"}
    sprite = (
        pixels(hull, 4, colors)
        + f'<g class="flip-a">{pixels(["..RRRRRRRRRRRRRRRR"], 4, rotor)}</g>'
        + f'<g class="flip-b">{pixels([".......RRRRRRR...."], 4, rotor)}</g>'
    )
    clouds = "".join(
        f'<g transform="translate({x} {y})"><g class="cloud"><path fill="#fff" opacity=".35" '
        'd="M0 12h12v-8h12v-4h24v4h12v8h12v10H0z"/></g></g>'
        for x, y in [(80, 52), (380, 78), (690, 46)]
    )
    style = (".cloud { animation: cloud 9s ease-in-out infinite alternate; }\n"
             "@keyframes cloud { to { transform: translateX(60px); } }")
    body = (
        clouds + title(summary)
        + '<circle cx="835" cy="72" r="24" fill="#fde68a"/>'
        + f'<polygon points="0,320 {ridge} 900,320" fill="#166534" stroke="#4ade80" stroke-width="2"/>'
        + '<g transform="translate(120 90)">'
        + f'<animateTransform class="motion" attributeName="transform" type="translate" values="{values}" '
          f'keyTimes="{times}" dur="24s" begin="-7s" repeatCount="indefinite"/>'
        + sprite + "</g>"
    )
    return frame(f"Helicopter flying over contribution mountains. {summary}", body, style,
                 background=("#0c4a6e", "#7c3aed"))


def garden(calendar, summary):
    totals = weekly_totals(calendar["weeks"])
    highest = max(totals) or 1
    left, soil = left_edge(len(totals)), 278
    plants = []
    for column, total in enumerate(totals):
        x = left + column * PITCH + 7
        if not total:
            plants.append(f'<path fill="#4d7c0f" d="M{x - 3} {soil - 6}h3v6h-3zM{x + 1} {soil - 4}h3v4h-3z"/>')
            continue
        top = round(soil - 20 - scaled(total, highest, 150))
        color = tier(total, highest)
        leaf = (soil + top) // 2
        plants.append(
            f'<g><animateTransform class="motion" attributeName="transform" type="rotate" '
            f'values="-2.5 {x} {soil};2.5 {x} {soil};-2.5 {x} {soil}" dur="4s" '
            f'begin="-{column * 0.17 % 4:.2f}s" repeatCount="indefinite"/>'
            f'<rect x="{x - 1}" y="{top}" width="3" height="{soil - top}" fill="#22c55e"/>'
            f'<path fill="#4ade80" d="M{x + 2} {leaf}h5v4h-5zM{x - 6} {leaf + 8}h5v4h-5z"/>'
            f'<path fill="{color}" d="M{x - 2} {top - 8}h5v5h5v5h-5v5h-5v-5h-5v-5h5z"/>'
            f'<rect x="{x - 2}" y="{top - 3}" width="5" height="5" fill="#fef08a"/></g>'
        )

    wings_open = ["PP.PP", "PPKPP", ".PKP."]
    wings_shut = [".P.P.", ".PKP.", "..K.."]
    butterflies = "".join(
        f'<g transform="translate({x} {y})"><g class="{name}">'
        f'<g class="flip-a">{pixels(wings_open, 4, {"P": color, "K": "#1c1917"})}</g>'
        f'<g class="flip-b">{pixels(wings_shut, 4, {"P": color, "K": "#1c1917"})}</g></g></g>'
        for name, x, y, color in [("fly-a", 120, 70, "#f472b6"), ("fly-b", 600, 90, "#38bdf8")]
    )
    style = (
        ".fly-a { animation: fly-a 11s ease-in-out infinite alternate; }\n"
        ".fly-b { animation: fly-b 13s ease-in-out infinite alternate; }\n"
        "@keyframes fly-a { 50% { transform: translate(150px, 50px); } to { transform: translate(300px, -10px); } }\n"
        "@keyframes fly-b { 50% { transform: translate(-120px, -40px); } to { transform: translate(-260px, 30px); } }"
    )
    body = (
        title(summary) + "".join(plants)
        + f'<rect y="{soil}" width="900" height="42" fill="#78350f"/>'
          f'<rect y="{soil}" width="900" height="5" fill="#65a30d"/>'
        + butterflies
    )
    return frame(f"Garden grown from weekly contributions. {summary}", body, style,
                 background=("#1e1b4b", "#0f766e"))


def snake(calendar, summary):
    weeks = calendar["weeks"]
    left, top, speed = left_edge(len(weeks)), 112, 170
    first, last = top + 7, top + 7 + 6 * PITCH
    # Weeks before the first active one are crossed in a straight line.
    opening = next((column for column, week in enumerate(weeks)
                    if any(day["contributionCount"] for day in week["contributionDays"])), 0)
    entry_x = left + 7 + opening * PITCH
    path, length, y = [f"M-40 {first}", f"H{entry_x}"], entry_x + 40, first
    column_start = {}
    for column in range(opening, len(weeks)):
        if column > opening:
            path.append(f"H{left + 7 + column * PITCH}")
            length += PITCH
        column_start[column] = (length, y)
        y = last if y == first else first
        path.append(f"V{y}")
        length += last - first
    path.append("H1100")
    length += 1100 - (left + 7 + (len(weeks) - 1) * PITCH)
    path, duration = "".join(path), length / speed

    board = []
    for column, row, x, cell_y, level in cells(weeks, top):
        board.append(square(x, cell_y, LEVELS["NONE"], 'opacity="0.45"'))
        if level != "NONE":
            distance, entry = column_start[column]
            eaten = (distance + abs(cell_y + 7 - entry)) / length
            board.append(square(x, cell_y, LEVELS[level], children=discrete("opacity", [1, 0], [0, eaten], duration)))

    segments = []
    for index in range(15, -1, -1):
        begin = -(duration - index * 11 / speed) if index else 0
        color = "#fde047" if not index else ("#a3e635" if index % 2 else "#22c55e")
        eyes = '<path fill="#0f172a" d="M1 -5h3v3h-3zM1 2h3v3h-3z"/>' if not index else ""
        segments.append(
            f'<g class="motion"><rect x="-7" y="-7" width="14" height="14" rx="4" fill="{color}"/>{eyes}'
            f'<animateMotion path="{path}" dur="{number(duration)}s" begin="{number(begin)}s" '
            'rotate="auto" repeatCount="indefinite"/></g>'
        )
    body = title(summary) + stars(30, 60) + "".join(board) + "".join(segments)
    return frame(f"Snake eating contribution cells. {summary}", body, background=("#052e16", "#0c3457"))


def languages(repositories, login):
    counted = [repo["primaryLanguage"] for repo in repositories
               if repo["primaryLanguage"] and repo["name"].lower() != login.lower()]
    colors = {language["name"]: language["color"] or "#94a3b8" for language in counted}
    ranking = sorted(Counter(language["name"] for language in counted).items(),
                     key=lambda item: (-item[1], item[0]))[:8]
    highest = ranking[0][1] if ranking else 1
    rows = []
    for index, (name, count) in enumerate(ranking):
        y = 56 + index * 31
        width = round(620 * count / highest)
        rows.append(
            f'<text x="160" y="{y + 15}" style="text-anchor:end">{escape(name)}</text>'
            f'<rect x="175" y="{y}" width="{width}" height="20" rx="6" fill="{colors[name]}">'
            f'<animate attributeName="width" from="0" to="{width}" dur="{1 + index * 0.2:.1f}s" fill="freeze"/></rect>'
            f'<text x="{190 + width}" y="{y + 15}" style="text-anchor:start">{count}</text>'
        )
    label = "Public repositories by primary language"
    return frame(label, title(label) + "".join(rows), background=("#0f172a", "#1e1b4b"))


def terminal():
    lines = [
        ("$ whoami", "Mete Baykal, software engineer"),
        ("$ cat location", "Ankara, Türkiye"),
        ("$ ls focus/", "backend  full-stack  games  simulations  tools"),
        ("$ cat stack.txt", "Java, Spring Boot, C++, Unreal, C#, Unity, Python"),
        ("$ cat motto", "Ship, learn, repeat."),
    ]
    duration, start = 20, 0.3
    rows, clips = [], []
    for index, text in enumerate(text for pair in lines for text in pair):
        y = 76 + index * 21
        typed = 0.9 if text.startswith("$") else 0.4
        begin, end = start / duration, (start + typed) / duration
        clips.append(f'<clipPath id="line{index}"><rect x="60" y="{y - 16}" height="22" width="780">'
                     + smooth("width", [0, 0, 780, 780], [0, begin, end, 1], duration)
                     + "</rect></clipPath>")
        color = "#4ade80" if text.startswith("$") else "#e0f2fe"
        rows.append(f'<text x="64" y="{y}" clip-path="url(#line{index})" '
                    f'style="text-anchor:start;fill:{color};font-size:15px">{escape(text)}</text>')
        start += typed + 0.2
    body = (
        f'<defs>{"".join(clips)}</defs>'
        '<rect x="40" y="18" width="820" height="286" rx="12" fill="#020617" stroke="#334155" stroke-width="2"/>'
        '<line x1="40" y1="48" x2="860" y2="48" stroke="#334155" stroke-width="2"/>'
        '<text x="450" y="38">mete@ankara: ~</text>'
        + "".join(rows)
        + '<rect class="flip-a" x="64" y="284" width="9" height="14" fill="#4ade80" style="animation-duration:1s"/>'
    )
    return frame("Terminal introducing Mete Baykal", body, background=("#1e1b4b", "#0f172a"))


def timeline(repositories):
    projects = sorted(
        (repo["createdAt"], FEATURED[repo["name"]]) for repo in repositories if repo["name"] in FEATURED
    )
    colors = ["#34d399", "#38bdf8", "#a78bfa", "#f472b6", "#fb923c", "#fde047"]
    nodes = []
    for index, (created, name) in enumerate(projects):
        x = 90 + index * 144
        above = index % 2 == 0
        text_y = 108 if above else 226
        date = datetime.fromisoformat(created.replace("Z", "+00:00")).strftime("%b %Y")
        color = colors[index % len(colors)]
        nodes.append(
            f'<line x1="{x}" y1="170" x2="{x}" y2="{138 if above else 202}" stroke="{color}" stroke-width="2"/>'
            f'<circle class="twinkle" cx="{x}" cy="170" r="16" fill="{color}" opacity=".35" '
            f'style="animation-delay:-{index * 0.6:.1f}s"/><circle cx="{x}" cy="170" r="8" fill="{color}"/>'
            f'<text x="{x}" y="{text_y}">{escape(name)}</text>'
            f'<text x="{x}" y="{text_y + 20}" style="fill:#94a3b8;font-size:12px">{date}</text>'
        )
    label = "Projects by the date they were added to GitHub"
    body = (
        title(label) + stars(40, 250)
        + '<line x1="40" y1="170" x2="860" y2="170" stroke="#475569" stroke-width="4"/>'
        + '<circle class="motion" cy="170" r="5" fill="#fff"><animate attributeName="cx" values="40;860" '
          'dur="8s" repeatCount="indefinite"/></circle>'
        + "".join(nodes)
    )
    return frame(label, body, background=("#0b1026", "#164e63"))


def fetch_repositories(login):
    reply = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={REPOSITORY_QUERY}", "-f", f"login={login}"],
        check=True, capture_output=True, text=True,
    )
    return json.loads(reply.stdout)["data"]["user"]["repositories"]["nodes"]


def main():
    login = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GITHUB_REPOSITORY_OWNER", "Liosdali")
    calendar = fetch_calendar(login)
    repositories = fetch_repositories(login)
    days = [day["contributionCount"] for week in calendar["weeks"] for day in week["contributionDays"]]
    current, longest = streaks(days)
    summary = (f"{calendar['totalContributions']:,} contributions in the last year  |  "
               f"current streak: {current} days  |  longest: {longest} days")

    panels = {build.__name__: build(calendar, summary)
              for build in (tank, city, space, helicopter, garden, snake)}
    panels["languages"] = languages(repositories, login)
    panels["terminal"] = terminal()
    panels["timeline"] = timeline(repositories)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, svg in panels.items():
        (OUTPUT / f"{name}.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
