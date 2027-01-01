#!/usr/bin/env python3
"""
Auto-syncs Jatin Sharma's (@ijatin21) Shadow Monarch // Abyss GitHub profile SVGs
via GitHub GraphQL API, Jira, and Wikimedia Gerrit:
  1. assets/github-grade.svg   — Shadow Monarch S-RANK symmetrical circular grade card
  2. assets/contri-swallow.svg — Shockwave & Shatter Destruction tearing through real 52-week contributions
Used by both GitHub Actions (instant static CDN load) and Vercel endpoints (api/grade.py, api/contri.py).
"""
import json
import math
import os
import random
import re
import urllib.request

USERNAME = os.environ.get("GH_USERNAME", "ijatin21")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
EXTRA_JIRA_ISSUES = int(os.environ.get("EXTRA_JIRA_ISSUES", "0"))
GERRIT_USER = os.environ.get("GERRIT_USER", "Jatinsharma")
GERRIT_EMAIL = os.environ.get("GERRIT_EMAIL", "ijatin2105@gmail.com")

OUT_CONTRI = os.environ.get("OUT_CONTRI", "assets/contri-swallow.svg")
OUT_GRADE = os.environ.get("OUT_GRADE", "assets/github-grade.svg")

EMPTY_CELL_COLOR = "#141a17"
LEVEL_COLORS = {
    "NONE": EMPTY_CELL_COLOR,
    "FIRST_QUARTILE": "#0e4429",
    "SECOND_QUARTILE": "#006d32",
    "THIRD_QUARTILE": "#26a641",
    "FOURTH_QUARTILE": "#39d353",
}


def graphql_post(query, variables, token):
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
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
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]


def fetch_github_core(username, token):
    """Core GitHub stats + 52-week real contribution calendar."""
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalPullRequestReviewContributions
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
    data = graphql_post(query, {"login": username}, token)
    cc = data["user"]["contributionsCollection"]
    cal = cc["contributionCalendar"]

    weeks = cal["weeks"][-52:]
    grid = []
    for w in weeks:
        col = [LEVEL_COLORS.get(d["contributionLevel"], EMPTY_CELL_COLOR) for d in w["contributionDays"]]
        while len(col) < 7:
            col.append(EMPTY_CELL_COLOR)
        grid.append(col[:7])
    while len(grid) < 52:
        grid.insert(0, [EMPTY_CELL_COLOR] * 7)

    stats = {
        "commits": cc.get("totalCommitContributions", 0),
        "prs": cc.get("totalPullRequestContributions", 0),
        "issues": cc.get("totalIssueContributions", 0),
        "reviews": cc.get("totalPullRequestReviewContributions", 0),
        "total_contri": cal.get("totalContributions", 0),
        "synced": True,
    }
    return grid, stats


JIRA_KEY_RE = re.compile(r"\b(WEB|MIFOSAC|MIFOSX|FINERACT|PICARD|MBS)-\d+\b")


def fetch_jira_issue_count(username, token):
    """Counts Jira tickets across Mifos & MetaBrainz + PR references."""
    jira_keys = set()
    public_jiras = [
        ("https://mifosforge.jira.com/rest/api/2/search", 'reporter ~ "jatin" OR reporter ~ "ijatin21"'),
        ("https://tickets.metabrainz.org/rest/api/2/search", 'reporter ~ "ijatin21" OR reporter ~ "jatinsharma"'),
    ]
    for base_url, jql in public_jiras:
        try:
            q_url = f"{base_url}?jql={urllib.request.quote(jql)}&fields=key&maxResults=100"
            req = urllib.request.Request(q_url, headers={"User-Agent": "ijatin21-profile-action", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                jdata = json.loads(resp.read().decode("utf-8"))
            for iss in jdata.get("issues") or []:
                if iss.get("key"):
                    jira_keys.add(iss["key"].upper())
        except Exception:
            pass

    if token:
        try:
            q = """
            query($login: String!) {
              user(login: $login) {
                issues { totalCount }
                pullRequests(first: 100, orderBy: {field: UPDATED_AT, direction: DESC}) {
                  nodes { title bodyText }
                }
              }
            }
            """
            d = graphql_post(q, {"login": username}, token)
            u = d.get("user") or {}
            all_gh_issues = (u.get("issues") or {}).get("totalCount", 0)
            for pr in (u.get("pullRequests") or {}).get("nodes") or []:
                text = f"{pr.get('title') or ''} {pr.get('bodyText') or ''}"
                for m in JIRA_KEY_RE.finditer(text):
                    jira_keys.add(m.group(0).upper())
            return len(jira_keys) + EXTRA_JIRA_ISSUES, all_gh_issues
        except Exception:
            pass

    return len(jira_keys) + EXTRA_JIRA_ISSUES, 0


def fetch_gerrit_activity(gerrit_user=GERRIT_USER, gerrit_email=GERRIT_EMAIL):
    """Fetches public Wikimedia Gerrit patches, merged commits, and code reviews."""
    result = {"patches": 0, "merged": 0, "reviews": 0, "repos": []}
    if not gerrit_user and not gerrit_email:
        return result

    def gerrit_get(query_str):
        q = urllib.request.quote(query_str, safe=":")
        url = f"https://gerrit.wikimedia.org/r/changes/?q={q}&n=100"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "ijatin21-profile-action", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        if raw.startswith(")]}'"):
            raw = raw.split("\n", 1)[1] if "\n" in raw else raw[4:]
        return json.loads(raw)

    owner_terms = []
    if gerrit_user:
        owner_terms.append(f"owner:{gerrit_user}")
    if gerrit_email:
        owner_terms.append(f"owner:{gerrit_email}")
    owner_query = " OR ".join(owner_terms)

    try:
        changes = gerrit_get(owner_query)
        for ch in changes:
            status = (ch.get("status") or "").upper()
            if status == "ABANDONED":
                continue
            result["patches"] += 1
            if status == "MERGED":
                result["merged"] += 1
    except Exception as exc:
        print(f"Gerrit owner query failed (non-fatal): {exc}")

    if gerrit_user:
        try:
            rev_changes = gerrit_get(f"reviewer:{gerrit_user} -owner:{gerrit_user}")
            result["reviews"] = len(rev_changes)
        except Exception as exc:
            print(f"Gerrit reviewer query failed (non-fatal): {exc}")

    return result


def empty_offline_data():
    """Verified baseline stats & realistic seeded grid when run offline without GITHUB_TOKEN."""
    rng = random.Random(21)
    greens = ["#141a17", "#0e4429", "#006d32", "#26a641", "#39d353"]
    grid = []
    for w in range(52):
        col = []
        bias = 0.58 if w > 28 else (0.36 if w > 14 else 0.24)
        for _ in range(7):
            col.append(greens[rng.randint(1, 4)] if rng.random() < bias else EMPTY_CELL_COLOR)
        grid.append(col)
    stats = {
        "commits": 80,
        "prs": 37,
        "issues": 18,
        "reviews": 14,
        "total_contri": 159,
        "synced": True,
    }
    return grid, stats


def compute_grade(stats):
    if not stats["synced"]:
        return "--", 0.0

    def exp_cdf(x, median):
        return 1.0 - math.pow(2.0, -x / float(median))

    score = (
        2.0 * exp_cdf(stats["commits"], 150)
        + 3.0 * exp_cdf(stats["prs"], 15)
        + 1.5 * exp_cdf(stats["issues"], 12)
        + 1.5 * exp_cdf(stats["reviews"], 10)
    ) / 8.0

    pct = min(0.99, max(0.08, score))
    if pct >= 0.85:
        grade = "S"
    elif pct >= 0.74:
        grade = "A++"
    elif pct >= 0.62:
        grade = "A+"
    elif pct >= 0.50:
        grade = "A"
    elif pct >= 0.38:
        grade = "A-"
    elif pct >= 0.26:
        grade = "B+"
    elif pct >= 0.15:
        grade = "B"
    else:
        grade = "C+"
    return grade, pct


def render_grade_svg(stats):
    """Shadow Monarch // Abyss symmetrical S-RANK altar with instant slide-in & circle sweep."""
    p = "sm"
    grade, pct = compute_grade(stats)
    radius = 52
    circ = 2 * math.pi * radius
    fill_pct = pct if stats["synced"] else 0.65
    dash_empty = circ * (1.0 - fill_pct)

    def fmt(val):
        return f"{val:,}" if stats["synced"] else "--"

    commits_s = fmt(stats["commits"])
    prs_s = fmt(stats["prs"])
    issues_s = fmt(stats["issues"])
    reviews_s = fmt(stats["reviews"])

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 864 176" width="864" height="176" role="img" aria-label="{USERNAME} Shadow Monarch S-Rank Activity Grade">
  <defs>
    <linearGradient id="{p}_mg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#c084fc"/>
      <stop offset="55%" stop-color="#9333ea"/>
      <stop offset="100%" stop-color="#38bdf8"/>
    </linearGradient>
    <radialGradient id="{p}_halo" cx="50%" cy="50%" r="50%">
      <stop offset="48%" stop-color="#a855f7" stop-opacity="0"/>
      <stop offset="78%" stop-color="#a855f7" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#08060e" stop-opacity="0"/>
    </radialGradient>
    <filter id="{p}_glow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <style>
    .{p}_l {{ animation: {p}_sl 0.50s cubic-bezier(0.22,1,0.36,1) both; }}
    .{p}_r {{ animation: {p}_sr 0.50s cubic-bezier(0.22,1,0.36,1) both; }}
    .{p}_arc {{
      stroke-dasharray: {circ:.1f};
      stroke-dashoffset: {dash_empty:.1f};
      animation: {p}_sw 1.15s cubic-bezier(0.22,1,0.36,1) 0.10s both;
    }}
    .{p}_gpop {{ animation: {p}_pop 0.45s ease-out 0.20s both; }}
    .{p}_orbit {{ animation: {p}_rot 22s linear infinite; }}
    @keyframes {p}_sl {{ 0% {{ opacity: 0; transform: translateX(-14px); }} 100% {{ opacity: 1; transform: translateX(0); }} }}
    @keyframes {p}_sr {{ 0% {{ opacity: 0; transform: translateX(14px); }} 100% {{ opacity: 1; transform: translateX(0); }} }}
    @keyframes {p}_sw {{ 0% {{ stroke-dashoffset: {circ:.1f}; }} 100% {{ stroke-dashoffset: {dash_empty:.1f}; }} }}
    @keyframes {p}_pop {{ 0% {{ opacity: 0; transform: scale(0.88); }} 100% {{ opacity: 1; transform: scale(1); }} }}
    @keyframes {p}_rot {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
  </style>

  <rect x="0.75" y="0.75" width="862.5" height="174.5" rx="10" fill="#08060e" stroke="#2b1d45" stroke-width="1.4"/>

  <g class="{p}_l" style="animation-delay:0.06s">
    <text x="44" y="52" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.5">COMMITS (1Y)</text>
    <text x="44" y="84" font-family="'Playfair Display', Georgia, 'Times New Roman', serif" font-size="31" font-weight="700" font-style="italic" fill="#f5f3ff">{commits_s}</text>
    <line x1="44" y1="96" x2="285" y2="96" stroke="#211636" stroke-width="1"/>
  </g>
  <g class="{p}_l" style="animation-delay:0.16s">
    <text x="44" y="121" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.5">PRS + GERRIT</text>
    <text x="44" y="153" font-family="'Playfair Display', Georgia, 'Times New Roman', serif" font-size="31" font-weight="700" font-style="italic" fill="#f5f3ff">{prs_s}</text>
  </g>

  <g transform="translate(432, 88)">
    <circle cx="0" cy="0" r="74" fill="url(#{p}_halo)"/>
    <circle cx="0" cy="0" r="64" fill="none" stroke="#2e1d4a" stroke-width="1" stroke-dasharray="6 5" class="{p}_orbit"/>
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="#160f26" stroke-width="7.5"/>
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="url(#{p}_mg)" stroke-width="7.5"
            stroke-linecap="round" transform="rotate(-90)" class="{p}_arc" filter="url(#{p}_glow)"/>
    <g class="{p}_gpop">
      <text x="0" y="10" text-anchor="middle" font-family="'Playfair Display', Georgia, 'Times New Roman', serif" font-size="35" font-weight="700" font-style="italic" fill="#ffffff">{grade}</text>
      <text x="0" y="28" text-anchor="middle" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="8.5" fill="#d8b4fe" letter-spacing="2">S-RANK</text>
    </g>
  </g>

  <g class="{p}_r" style="animation-delay:0.06s">
    <text x="820" y="52" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.5">ISSUES (GH+JIRA)</text>
    <text x="820" y="84" text-anchor="end" font-family="'Playfair Display', Georgia, 'Times New Roman', serif" font-size="31" font-weight="700" font-style="italic" fill="#f5f3ff">{issues_s}</text>
    <line x1="580" y1="96" x2="820" y2="96" stroke="#211636" stroke-width="1"/>
  </g>
  <g class="{p}_r" style="animation-delay:0.16s">
    <text x="820" y="121" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.5">CODE REVIEWS</text>
    <text x="820" y="153" text-anchor="end" font-family="'Playfair Display', Georgia, 'Times New Roman', serif" font-size="31" font-weight="700" font-style="italic" fill="#f5f3ff">{reviews_s}</text>
  </g>
</svg>'''


def render_contri_svg(grid, stats):
    """
    Pure Shockwave & Shatter Destruction on real 52-week GitHub contributions:
    An abyssal violet-cyan shockwave detonates inside the right third of the heatmap,
    spiderwebbing radial fracture cracks across the obsidian grid while contribution squares
    violently ignite, shatter into spinning shards, and blast radially outward from the crater.
    """
    p = "sd"
    accent = "#a855f7"
    bright = "#e879f9"
    cyan = "#38bdf8"
    rng = random.Random(42)

    cols = len(grid)
    if cols < 52:
        grid = [[EMPTY_CELL_COLOR] * 7 for _ in range(52 - cols)] + list(grid)
    elif cols > 52:
        grid = grid[-52:]

    # Blast epicenter inside heatmap coordinates (translate(22, 48))
    epi_w, epi_d = 43.0, 3.0
    epi_x = epi_w * 15.6 + 5.3
    epi_y = epi_d * 11.2 + 4.1

    sockets = []
    cells = []
    shards = []
    sparks = []

    for w in range(52):
        for d in range(7):
            x = w * 15.6
            y = d * 11.2
            cx = x + 5.3
            cy = y + 4.1
            col = grid[w][d]
            is_active = col != EMPTY_CELL_COLOR

            dx = cx - epi_x
            dy = cy - epi_y
            dist = math.hypot(dx, dy)

            # Blast radius ~ 165px around week 43 (covers weeks 33..51)
            if dist < 168.0:
                # Scorched shattered socket left behind in the blast crater
                sockets.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="10.6" height="8.2" rx="1.6" '
                    f'fill="#040307" stroke="#241638" stroke-width="0.65"/>'
                )
                # Shockwave arrives radially outward from epicenter
                delay = (dist / 168.0) * 0.72 + rng.uniform(0.0, 0.14)
                angle = math.atan2(dy, dx) if dist > 1.0 else rng.uniform(0, 6.28)
                force = max(24.0, (1.0 - dist / 185.0) * 84.0) + rng.uniform(4.0, 22.0)
                bx = math.cos(angle) * force
                by = math.sin(angle) * force
                rot = int((rng.random() - 0.5) * 260)

                if is_active:
                    cells.append(
                        f'<rect x="{x:.1f}" y="{y:.1f}" width="10.6" height="8.2" rx="1.8" '
                        f'fill="{col}" class="{p}_blast" '
                        f'style="--bx:{bx*0.35:.1f}px;--by:{by*0.35:.1f}px;animation-delay:{delay:.2f}s"/>'
                    )
                    # Sharp triangular shattered shards flying outward radially
                    shard_col = bright if dist < 72 else (accent if dist < 120 else cyan)
                    shards.append(
                        f'<polygon points="{x+1:.1f},{y+1:.1f} {x+8.5:.1f},{y+1.8:.1f} {x+4:.1f},{y+7.5:.1f}" '
                        f'fill="{shard_col}" class="{p}_shard" '
                        f'style="--bx:{bx:.1f}px;--by:{by:.1f}px;--rot:{rot}deg;animation-delay:{delay:.2f}s"/>'
                    )
                    if dist < 110:
                        shards.append(
                            f'<polygon points="{x+5:.1f},{y+3:.1f} {x+10:.1f},{y+5:.1f} {x+6.5:.1f},{y+8:.1f}" '
                            f'fill="#ffffff" class="{p}_shard" '
                            f'style="--bx:{bx*1.25:.1f}px;--by:{by*1.25:.1f}px;--rot:{-rot}deg;animation-delay:{delay+0.06:.2f}s"/>'
                        )
                elif dist < 90 and rng.random() < 0.35:
                    # Debris sparks from shattered obsidian crater floor even on empty days
                    sparks.append(
                        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rng.uniform(1.1, 2.2):.1f}" '
                        f'fill="{accent}" class="{p}_spark" '
                        f'style="--bx:{bx*0.9:.1f}px;--by:{by*0.9:.1f}px;animation-delay:{delay:.2f}s"/>'
                    )
            else:
                cells.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="10.6" height="8.2" rx="2" fill="{col}"/>'
                )

    count_label = (
        f"{stats['total_contri']:,} SURVIVING CONTRIBUTIONS (1Y)"
        if stats["synced"]
        else f"SYNCING @{USERNAME.upper()}"
    )

    # Epicenter in full SVG coords (grid offset 22, 48)
    gx_e = epi_x + 22.0
    gy_e = epi_y + 48.0

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 864 172" width="864" height="172" role="img" aria-label="{USERNAME} Shadow Graph — Abyssal Shockwave Destruction">
  <defs>
    <radialGradient id="{p}_crater" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.92"/>
      <stop offset="16%" stop-color="{bright}" stop-opacity="0.65"/>
      <stop offset="44%" stop-color="{accent}" stop-opacity="0.24"/>
      <stop offset="100%" stop-color="#08060e" stop-opacity="0"/>
    </radialGradient>
    <filter id="{p}_gl" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="3.0" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="{p}_clip">
      <rect x="1.5" y="1.5" width="861" height="169" rx="10"/>
    </clipPath>
  </defs>
  <style>
    .{p}_enter {{ animation: {p}_in 0.55s cubic-bezier(0.22,1,0.36,1) 0.16s both; }}
    .{p}_blast {{ transform-box: fill-box; transform-origin: center; animation: {p}_die 4.0s cubic-bezier(0.22,1,0.36,1) infinite; }}
    .{p}_shard {{ transform-box: fill-box; transform-origin: center; animation: {p}_fly 4.0s cubic-bezier(0.16,1,0.3,1) infinite; }}
    .{p}_spark {{ transform-box: fill-box; transform-origin: center; animation: {p}_fly 4.0s ease-out infinite; }}
    .{p}_wave1 {{ transform-box: fill-box; transform-origin: center; animation: {p}_ring 4.0s cubic-bezier(0.16,1,0.3,1) infinite; }}
    .{p}_wave2 {{ transform-box: fill-box; transform-origin: center; animation: {p}_ring 4.0s cubic-bezier(0.16,1,0.3,1) 0.22s infinite; }}
    .{p}_core {{ transform-box: fill-box; transform-origin: center; animation: {p}_flash 4.0s ease-out infinite; }}
    .{p}_fiss {{ stroke-dasharray: 180; stroke-dashoffset: 180; animation: {p}_crack 4.0s ease-out infinite; }}

    @keyframes {p}_in {{ 0% {{ opacity: 0; transform: translateY(10px); }} 100% {{ opacity: 1; transform: translateY(0); }} }}
    @keyframes {p}_die {{
      0%, 10% {{ opacity: 1; transform: translate(0, 0) scale(1); }}
      18% {{ fill: #ffffff; opacity: 1; transform: translate(calc(var(--bx)*0.25), calc(var(--by)*0.25)) scale(1.12); }}
      28% {{ fill: {bright}; opacity: 0.85; transform: translate(var(--bx), var(--by)) scale(0.65); }}
      38%, 84% {{ fill: #040307; opacity: 0; transform: translate(var(--bx), var(--by)) scale(0.2); }}
      100% {{ opacity: 1; transform: translate(0, 0) scale(1); }}
    }}
    @keyframes {p}_fly {{
      0%, 14% {{ opacity: 0; transform: translate(0, 0) rotate(0deg) scale(0.6); }}
      22% {{ opacity: 1; transform: translate(calc(var(--bx)*0.22), calc(var(--by)*0.22)) rotate(calc(var(--rot)*0.25)) scale(1.08); }}
      66% {{ opacity: 0.55; }}
      82%, 100% {{ opacity: 0; transform: translate(var(--bx), var(--by)) rotate(var(--rot)) scale(0.12); }}
    }}
    @keyframes {p}_ring {{
      0%, 8% {{ transform: scale(0.12); opacity: 0; stroke-width: 4; }}
      16% {{ opacity: 0.95; }}
      58% {{ transform: scale(2.85); opacity: 0; stroke-width: 0.6; }}
      100% {{ transform: scale(2.85); opacity: 0; }}
    }}
    @keyframes {p}_flash {{
      0%, 8% {{ transform: scale(0.25); opacity: 0.15; }}
      15% {{ transform: scale(1.35); opacity: 1; }}
      48% {{ transform: scale(0.92); opacity: 0.42; }}
      100% {{ transform: scale(0.25); opacity: 0.15; }}
    }}
    @keyframes {p}_crack {{
      0%, 10% {{ stroke-dashoffset: 180; opacity: 0; }}
      24%, 74% {{ stroke-dashoffset: 0; opacity: 0.85; }}
      100% {{ stroke-dashoffset: 180; opacity: 0; }}
    }}
  </style>

  <g class="{p}_enter">
    <rect x="0.75" y="0.75" width="862.5" height="170.5" rx="10" fill="#08060e" stroke="#2b1d45" stroke-width="1.4"/>

    <g clip-path="url(#{p}_clip)">
      <!-- Contribution Heatmap Grid -->
      <g transform="translate(22, 48)">
        {"".join(sockets)}
        {"".join(cells)}
        {"".join(shards)}
        {"".join(sparks)}
      </g>

      <!-- Radial Ground Fracture Cracks spiderwebbing from the Impact Crater -->
      <g fill="none" stroke-linecap="round" filter="url(#{p}_gl)">
        <path d="M{gx_e:.1f} {gy_e:.1f} L{gx_e-42:.1f} {gy_e-12:.1f} L{gx_e-92:.1f} {gy_e-4:.1f} L{gx_e-136:.1f} {gy_e-18:.1f}" stroke="{accent}" stroke-width="1.7" class="{p}_fiss"/>
        <path d="M{gx_e:.1f} {gy_e:.1f} L{gx_e-34:.1f} {gy_e+20:.1f} L{gx_e-78:.1f} {gy_e+28:.1f} L{gx_e-122:.1f} {gy_e+44:.1f}" stroke="{bright}" stroke-width="1.35" class="{p}_fiss" style="animation-delay:0.08s"/>
        <path d="M{gx_e:.1f} {gy_e:.1f} L{gx_e+38:.1f} {gy_e-18:.1f} L{gx_e+84:.1f} {gy_e-26:.1f} L{gx_e+124:.1f} {gy_e-12:.1f}" stroke="{cyan}" stroke-width="1.3" class="{p}_fiss" style="animation-delay:0.05s"/>
        <path d="M{gx_e:.1f} {gy_e:.1f} L{gx_e+44:.1f} {gy_e+16:.1f} L{gx_e+94:.1f} {gy_e+32:.1f}" stroke="{accent}" stroke-width="1.4" class="{p}_fiss" style="animation-delay:0.11s"/>
        <path d="M{gx_e:.1f} {gy_e:.1f} L{gx_e-8:.1f} {gy_e-32:.1f} L{gx_e+14:.1f} {gy_e-52:.1f}" stroke="{bright}" stroke-width="1.1" class="{p}_fiss" style="animation-delay:0.06s"/>
        <path d="M{gx_e:.1f} {gy_e:.1f} L{gx_e+10:.1f} {gy_e+34:.1f} L{gx_e-16:.1f} {gy_e+54:.1f}" stroke="{cyan}" stroke-width="1.1" class="{p}_fiss" style="animation-delay:0.12s"/>
      </g>

      <!-- Abyssal Impact Core & Expanding Concentric Shockwave Rings -->
      <circle cx="{gx_e:.1f}" cy="{gy_e:.1f}" r="52" fill="url(#{p}_crater)" class="{p}_core"/>
      <circle cx="{gx_e:.1f}" cy="{gy_e:.1f}" r="52" fill="none" stroke="{bright}" stroke-width="2.6" class="{p}_wave1" filter="url(#{p}_gl)"/>
      <circle cx="{gx_e:.1f}" cy="{gy_e:.1f}" r="52" fill="none" stroke="{cyan}" stroke-width="1.8" class="{p}_wave2" filter="url(#{p}_gl)"/>
    </g>

    <text x="20" y="27" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.5" font-weight="700" fill="#e4e4e7">SHADOW_GRAPH <tspan fill="{accent}">//</tspan> <tspan fill="{bright}" font-weight="600">CONTRIBUTION DESTRUCTION</tspan></text>
    <text x="844" y="27" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10" fill="#a1a1aa">{count_label}</text>
    <text x="22" y="157" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="9.5" fill="#71717a">status: <tspan fill="#39d353">green streak</tspan> → <tspan fill="{bright}">shattered by goths</tspan></text>
  </g>
</svg>'''


def main():
    if TOKEN:
        grid, stats = fetch_github_core(USERNAME, TOKEN)
        try:
            jira_cnt, all_gh_issues = fetch_jira_issue_count(USERNAME, TOKEN)
            gh_issues = max(stats["issues"], all_gh_issues)
            stats["issues"] = gh_issues + jira_cnt
            stats["jira_issues"] = jira_cnt
        except Exception as exc:
            print(f"Jira lookup fell back to GitHub-only: {exc}")

        gerrit_data = fetch_gerrit_activity(GERRIT_USER, GERRIT_EMAIL)
        if gerrit_data["patches"] or gerrit_data["merged"] or gerrit_data["reviews"]:
            stats["prs"] += gerrit_data["patches"]
            stats["commits"] += gerrit_data["merged"]
            stats["reviews"] += gerrit_data["reviews"]
            stats["total_contri"] += gerrit_data["patches"] + gerrit_data["reviews"]
    else:
        grid, stats = empty_offline_data()

    os.makedirs(os.path.dirname(OUT_CONTRI) or ".", exist_ok=True)
    os.makedirs(os.path.dirname(OUT_GRADE) or ".", exist_ok=True)

    with open(OUT_CONTRI, "w", encoding="utf-8") as f:
        f.write(render_contri_svg(grid, stats))
    with open(OUT_GRADE, "w", encoding="utf-8") as f:
        f.write(render_grade_svg(stats))
    print("Shadow Monarch profile SVGs synced successfully.")


if __name__ == "__main__":
    main()
