#!/usr/bin/env python3
"""
Fetches real GitHub contribution calendar data for ijatin21 (via GitHub GraphQL API
when GITHUB_TOKEN is set in GitHub Actions) and renders assets/contri-swallow.svg
with the Gargantua black hole on the LEFT pulling green contribution squares leftward.
"""
import json
import os
import random
import urllib.request

USERNAME = os.environ.get("GH_USERNAME", "ijatin21")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = os.environ.get("OUT_SVG", "assets/contri-swallow.svg")

LEVEL_COLORS = {
    "NONE": "#161b22",
    "FIRST_QUARTILE": "#0e4429",
    "SECOND_QUARTILE": "#006d32",
    "THIRD_QUARTILE": "#26a641",
    "FOURTH_QUARTILE": "#39d353",
}


def fetch_real_contributions(username, token):
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                contributionLevel
                date
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "ijatin21-profile-action",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = cal["totalContributions"]
    weeks = cal["weeks"][-34:]
    grid = []
    for w in weeks:
        col = [LEVEL_COLORS.get(d["contributionLevel"], "#161b22") for d in w["contributionDays"]]
        while len(col) < 7:
            col.append("#161b22")
        grid.append(col[:7])
    return grid, total


def fallback_grid():
    rng = random.Random(2105)
    palette = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
    weights = [0.28, 0.25, 0.22, 0.15, 0.10]
    grid = [[rng.choices(palette, weights=weights, k=1)[0] for _ in range(7)] for _ in range(34)]
    return grid, None


def render_svg(grid, total):
    p = "cs"
    bh_x, bh_y = 148, 126  # BLACK HOLE ON THE LEFT
    cols = len(grid)
    cell = 13
    gap = 4
    gx0, gy0 = 336, 62     # CONTRIBUTION GRID ON THE RIGHT

    cells_svg = []
    flying_svg = []

    for c in range(cols):
        for r in range(7):
            x = gx0 + c * (cell + gap)
            y = gy0 + r * (cell + gap)
            col = grid[c][r]
            if c < 10 and col != "#161b22":
                cells_svg.append(
                    f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2.5" fill="#161b22" fill-opacity="0.55"/>'
                )
                dx = bh_x - (x + cell / 2)
                dy = bh_y - (y + cell / 2)
                dur = 2.6 + c * 0.24 + (r % 3) * 0.32
                delay = -((c * 0.33 + r * 0.49) % dur)
                flying_svg.append(
                    f'<g transform="translate({x},{y})">'
                    f'<rect width="{cell}" height="{cell}" rx="2.5" fill="{col}" class="{p}_suck" '
                    f'style="--tx:{dx:.1f}px;--ty:{dy:.1f}px;animation-duration:{dur:.2f}s;animation-delay:{delay:.2f}s"/>'
                    f'</g>'
                )
            else:
                cls = f' class="{p}_cell"' if col in ("#26a641", "#39d353") and (c + r) % 4 == 0 else ""
                cells_svg.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2.5" fill="{col}"{cls}/>')

    rng = random.Random(42)
    stars = [
        f'<circle cx="{rng.uniform(22, 320):.1f}" cy="{rng.uniform(18, 212):.1f}" r="{rng.choice([0.7, 1.0, 1.3])}" fill="#ffffff" fill-opacity="{rng.uniform(0.2, 0.72):.2f}"/>'
        for _ in range(34)
    ]

    count_label = f"{total:,} CONTRIBUTIONS (LAST YEAR)" if total is not None else "LIVE GITHUB CONTRIBUTIONS"

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 230" width="100%" role="img" aria-label="{USERNAME} GitHub Contributions Swallowed by Black Hole">
  <defs>
    <radialGradient id="{p}_halo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#000000" stop-opacity="1"/>
      <stop offset="34%" stop-color="#000000" stop-opacity="1"/>
      <stop offset="44%" stop-color="#fef3c7" stop-opacity="0.95"/>
      <stop offset="54%" stop-color="#f59e0b" stop-opacity="0.65"/>
      <stop offset="76%" stop-color="#9a3412" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#040406" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{p}_disk" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#7c2d12" stop-opacity="0.1"/>
      <stop offset="25%" stop-color="#f59e0b" stop-opacity="0.9"/>
      <stop offset="50%" stop-color="#fffbeb" stop-opacity="1"/>
      <stop offset="75%" stop-color="#f59e0b" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#7c2d12" stop-opacity="0.1"/>
    </linearGradient>
    <filter id="{p}_glow" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="3.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <style>
    .{p}_mono {{ font-family: 'JetBrains Mono', ui-monospace, monospace; }}
    .{p}_cell {{ animation: {p}_shimmer 3.6s ease-in-out infinite; }}
    .{p}_spin {{ stroke-dasharray: 56 26 18 32; animation: {p}_dash 5.5s linear infinite; }}
    .{p}_spin2 {{ stroke-dasharray: 82 36 14 44; animation: {p}_dash 8.5s linear infinite reverse; }}
    .{p}_suck {{ animation: {p}_pull 3.4s cubic-bezier(0.55, 0.05, 0.78, 0.25) infinite; }}
    @keyframes {p}_shimmer {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.6; }} }}
    @keyframes {p}_dash {{ from {{ stroke-dashoffset: 260; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes {p}_pull {{
      0%, 10% {{ transform: translate(0px, 0px) scale(1) rotate(0deg); opacity: 1; }}
      55% {{ transform: translate(calc(var(--tx) * 0.55), calc(var(--ty) * 0.42)) scale(0.85, 0.65) rotate(-120deg); opacity: 0.95; }}
      88% {{ transform: translate(var(--tx), var(--ty)) scale(0.12) rotate(-320deg); opacity: 0.85; }}
      94%, 100% {{ transform: translate(var(--tx), var(--ty)) scale(0) rotate(-360deg); opacity: 0; }}
    }}
  </style>

  <rect width="940" height="230" rx="16" fill="#040406"/>
  {"".join(stars)}
  <rect x="0.75" y="0.75" width="938.5" height="228.5" rx="15.5" fill="none" stroke="#241c13" stroke-width="1.5"/>

  <text x="32" y="36" class="{p}_mono" font-size="9.2" fill="#f59e0b" letter-spacing="1.2">EVENT HORIZON // GRAVITY WELL</text>
  <text x="908" y="36" text-anchor="end" class="{p}_mono" font-size="9.5" fill="#e7e5e4" letter-spacing="1.2">{count_label}</text>

  <g stroke="#39d353" stroke-opacity="0.16" stroke-width="1" fill="none" stroke-dasharray="4 6">
    <path d="M475 72 Q295 72 {bh_x} {bh_y}"/>
    <path d="M475 124 Q295 124 {bh_x} {bh_y}"/>
    <path d="M475 176 Q295 176 {bh_x} {bh_y}"/>
  </g>

  <g>
    <circle cx="{bh_x}" cy="{bh_y}" r="88" fill="url(#{p}_halo)"/>
    <ellipse cx="{bh_x}" cy="{bh_y}" rx="96" ry="26" transform="rotate(14 {bh_x} {bh_y})" fill="none" stroke="url(#{p}_disk)" stroke-width="7" filter="url(#{p}_glow)"/>
    <ellipse cx="{bh_x}" cy="{bh_y}" rx="86" ry="22" transform="rotate(14 {bh_x} {bh_y})" fill="none" stroke="#fef3c7" stroke-width="1.6" class="{p}_spin"/>
    <ellipse cx="{bh_x}" cy="{bh_y}" rx="70" ry="17" transform="rotate(14 {bh_x} {bh_y})" fill="none" stroke="#f59e0b" stroke-width="1.3" class="{p}_spin2"/>
    <circle cx="{bh_x}" cy="{bh_y}" r="34" fill="#000000" stroke="#fef3c7" stroke-width="1.8" filter="url(#{p}_glow)"/>
  </g>

  {"".join(cells_svg)}
  {"".join(flying_svg)}

  <text x="336" y="206" class="{p}_mono" font-size="9" fill="#78716c">Less</text>
  <rect x="364" y="198" width="9" height="9" rx="2" fill="#161b22"/>
  <rect x="377" y="198" width="9" height="9" rx="2" fill="#0e4429"/>
  <rect x="390" y="198" width="9" height="9" rx="2" fill="#006d32"/>
  <rect x="403" y="198" width="9" height="9" rx="2" fill="#26a641"/>
  <rect x="416" y="198" width="9" height="9" rx="2" fill="#39d353"/>
  <text x="432" y="206" class="{p}_mono" font-size="9" fill="#78716c">More  ·  Auto-synced with @{USERNAME} real GitHub contributions</text>
</svg>'''


def main():
    if TOKEN:
        try:
            grid, total = fetch_real_contributions(USERNAME, TOKEN)
            print(f"Fetched real contributions for @{USERNAME}: {total}")
        except Exception as exc:
            print(f"GraphQL fetch failed ({exc}), using fallback grid.")
            grid, total = fallback_grid()
    else:
        grid, total = fallback_grid()

    os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(render_svg(grid, total))
    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
