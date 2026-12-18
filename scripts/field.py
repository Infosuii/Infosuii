#!/usr/bin/env python3
"""Draw the last 52 weeks of GitHub contributions as a field of silver grass.

One stalk per week: a taller stalk means more contributions that week, and the
three busiest weeks get red plumes. The workflow in .github/workflows/field.yml
runs this once a day with its own GITHUB_TOKEN. Standard library only.
"""
import base64
import datetime as dt
import json
import math
import os
import random
import urllib.request

USER = os.environ.get("GH_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER", "")
TOKEN = os.environ.get("GH_TOKEN", "")
OUT = os.environ.get("OUT", "assets/field.svg")
# Optional painted backdrop, embedded so the SVG stays one file.
BACKDROP = os.environ.get("BACKDROP", "assets/field-bg.jpg")

# Same palette and fonts as the cards in assets/.
BG, BORDER, RULE = "#0E0D10", "#2C262B", "#221E23"
TEXT, LABEL, ACCENT = "#ECE5D8", "#9A9088", "#E5484D"
SILVER, OLIVE = "#B9B2A3", "#6E7052"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
SANS = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"

W, H = 1000, 330
LEFT, RIGHT = 48, 952
GROUND = 268
TALLEST = 140
AXIS = 64  # width of the scale column on the left

QUERY = """query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def fetch_weeks():
    """Return [(week_start, contributions)] for the last 52 calendar weeks."""
    today = dt.date.today()
    start = today - dt.timedelta(days=364)  # the API allows at most one year
    body = json.dumps({
        "query": QUERY,
        "variables": {"login": USER, "from": f"{start}T00:00:00Z", "to": f"{today}T23:59:59Z"},
    }).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "field-svg",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if data.get("errors"):
        raise SystemExit(f"GitHub API error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    out = []
    for week in weeks:
        days = week["contributionDays"]
        out.append((dt.date.fromisoformat(days[0]["date"]), sum(d["contributionCount"] for d in days)))
    # The oldest week is cut short by the one-year limit, so drop it.
    return out[-52:]


def month_labels(weeks, xs):
    """Label each week that contains the 1st of a month, skipping crowded ones."""
    labels, last_x = [], -999.0
    for (start, _), x in zip(weeks, xs):
        for offset in range(7):
            day = start + dt.timedelta(days=offset)
            if day.day == 1:
                if x - last_x >= 44 and LEFT + AXIS <= x <= RIGHT - 16:
                    labels.append((x, day.strftime("%b").upper()))
                    last_x = x
                break
    return labels


def scale(peak):
    """A round top value and 3-5 evenly spaced ticks for the left-hand scale."""
    if peak <= 0:
        return 1, [0, 1]
    mag = 10 ** math.floor(math.log10(peak / 3))
    step = next(m * mag for m in (1, 2, 5, 10) if m * mag >= peak / 3)
    step = max(int(step), 1)
    top = math.ceil(peak / step) * step
    return top, list(range(0, top + 1, step))


def backdrop():
    """The card's background: the painting if assets/field-bg.jpg exists, darkened most behind the header."""
    parts = [
        "<defs>"
        f'<clipPath id="inside"><rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="16"/></clipPath>'
        '<linearGradient id="shade" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{BG}" stop-opacity="0.86"/>'
        f'<stop offset="0.35" stop-color="{BG}" stop-opacity="0.6"/>'
        f'<stop offset="1" stop-color="{BG}" stop-opacity="0.35"/></linearGradient>'
        "</defs>",
        '<g clip-path="url(#inside)">',
        f'<rect width="{W}" height="{H}" fill="{BG}"/>',
    ]
    if os.path.exists(BACKDROP):
        with open(BACKDROP, "rb") as f:
            data = base64.b64encode(f.read()).decode()
        parts.append(f'<image width="{W}" height="{H}" preserveAspectRatio="xMidYMid slice" '
                     f'href="data:image/jpeg;base64,{data}"/>')
        parts.append(f'<rect width="{W}" height="{H}" fill="url(#shade)"/>')
    parts.append("</g>")
    parts.append(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="16" fill="none" stroke="{BORDER}" stroke-width="2"/>')
    return parts


def render(weeks):
    counts = [count for _, count in weeks]
    total = sum(counts)
    peak = max(counts, default=0)
    busiest = sorted((i for i, c in enumerate(counts) if c > 0), key=lambda i: (-counts[i], -i))[:3]
    rng = random.Random(USER)  # the same field shape every day for the same user

    n = len(weeks)
    first = LEFT + AXIS + 12
    step = (RIGHT - 40 - first) / max(n - 1, 1)  # leaves room for the last plume
    xs = [first + i * step for i in range(n)]
    top, ticks = scale(peak)

    def y(value):
        return GROUND - TALLEST * value / top

    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="The field: {total:,} contributions in the last 52 weeks">',
        "<style>"
        f".sans{{font-family:{SANS}}} .mono{{font-family:{MONO}}}"
        f".field{{animation:sway 7s ease-in-out infinite;transform-box:view-box;transform-origin:0 {GROUND}px}}"
        "@keyframes sway{0%,100%{transform:skewX(0deg)}50%{transform:skewX(-2deg)}}"
        "@media (prefers-reduced-motion: reduce){.field{animation:none}}"
        "</style>",
        *backdrop(),
        f'<text xml:space="preserve" x="{LEFT}" y="56" class="sans" font-size="15" font-weight="700" letter-spacing="3" '
        f'fill="{ACCENT}">THE FIELD <tspan fill="{LABEL}" font-weight="400" letter-spacing="1">· contributions</tspan></text>',
        f'<text x="{LEFT}" y="86" class="mono" font-size="16" fill="{TEXT}">'
        f'52 weeks, one stalk each · height = contributions · red: top 3</text>',
        f'<text xml:space="preserve" x="{RIGHT}" y="56" text-anchor="end" class="mono" font-size="16" fill="{TEXT}">'
        f'<tspan fill="{ACCENT}">{total:,}</tspan> contributions</text>',
        f'<text x="{RIGHT}" y="86" text-anchor="end" class="mono" font-size="16" fill="{LABEL}">'
        f'busiest week: {peak}</text>',
        f'<line x1="{LEFT}" y1="104" x2="{RIGHT}" y2="104" stroke="{RULE}" stroke-width="2"/>',
    ]

    # scale: contributions per week, with faint gridlines
    for value in ticks:
        gy = y(value)
        if value:
            s.append(f'<line x1="{LEFT + AXIS}" y1="{gy:.1f}" x2="{RIGHT}" y2="{gy:.1f}" '
                     f'stroke="{BORDER}" stroke-width="1" stroke-dasharray="2 6"/>')
        s.append(f'<text x="{LEFT + AXIS - 14}" y="{gy + 5:.1f}" text-anchor="end" class="mono" font-size="14" '
                 f'fill="{LABEL}">{value:,}</text>')
    s.append('<g class="field" fill="none" stroke-linecap="round">')

    for i, (x, count) in enumerate(zip(xs, counts)):
        lean = rng.uniform(2.0, 9.0)
        if count == 0:
            s.append(f'<circle cx="{x:.1f}" cy="{GROUND}" r="1.8" fill="{OLIVE}"/>')  # nothing that week
            continue
        height = max(GROUND - y(count), 3)
        tx, ty = x + lean, GROUND - height
        s.append(
            f'<path d="M{x:.1f},{GROUND} Q{x + lean * 0.2:.1f},{GROUND - height * 0.55:.1f} {tx:.1f},{ty:.1f}" '
            f'stroke="{OLIVE}" stroke-width="2"/>'
        )
        plume = ACCENT if i in busiest else SILVER
        for k in range(7):  # a soft fan of strands drooping to the right, like a silver-grass head
            angle = math.radians(-30 + k * 15)
            length = 8 + (k % 3) * 3 + min(height, 60) / 12
            ex, ey = tx + length * math.cos(angle), ty + length * math.sin(angle)
            cx, cy = tx + 0.55 * length * math.cos(angle), ty + 0.55 * length * math.sin(angle) - 3
            s.append(
                f'<path d="M{tx:.1f},{ty:.1f} Q{cx:.1f},{cy:.1f} {ex:.1f},{ey:.1f}" '
                f'stroke="{plume}" stroke-width="1.2" opacity="0.85"/>'
            )
    s.append("</g>")

    s.append(f'<line x1="{LEFT + AXIS}" y1="{GROUND + 1}" x2="{RIGHT}" y2="{GROUND + 1}" stroke="{RULE}" stroke-width="2"/>')
    for x, label in month_labels(weeks, xs):
        s.append(f'<text x="{x:.1f}" y="{H - 26}" text-anchor="middle" class="mono" font-size="15" fill="{LABEL}">{label}</text>')
    s.append("</svg>")
    return "\n".join(s) + "\n"


def main():
    if not USER or not TOKEN:
        raise SystemExit("Set GH_USER and GH_TOKEN (the workflow does this for you).")
    weeks = fetch_weeks()
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(render(weeks))
    print(f"Drew {len(weeks)} weeks, {sum(c for _, c in weeks)} contributions, to {OUT}")


if __name__ == "__main__":
    main()
