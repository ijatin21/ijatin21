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

OUT_CONTRI = os.environ.get("OUT_CONTRI", "assets/shadow-contri-v2.svg")
OUT_GRADE = os.environ.get("OUT_GRADE", "assets/shadow-grade.svg")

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
    """Exact real synced GitHub contribution grid & live baseline stats (167 contributions)."""
    grid = [[EMPTY_CELL_COLOR] * 7 for _ in range(52)]
    real_cells = [
        (34, 5, "#0e4429"),
        (47, 4, "#0e4429"), (47, 5, "#0e4429"), (47, 6, "#0e4429"),
        (48, 0, "#0e4429"), (48, 3, "#006d32"), (48, 4, "#0e4429"), (48, 5, "#0e4429"),
        (49, 0, "#0e4429"), (49, 1, "#39d353"), (49, 2, "#0e4429"), (49, 3, "#0e4429"),
        (49, 4, "#006d32"), (49, 5, "#0e4429"), (49, 6, "#0e4429"),
        (50, 0, "#0e4429"), (50, 1, "#006d32"), (50, 2, "#0e4429"), (50, 3, "#26a641"),
        (50, 4, "#006d32"), (50, 5, "#0e4429"), (50, 6, "#006d32"),
        (51, 0, "#39d353"), (51, 1, "#39d353"), (51, 2, "#39d353"), (51, 3, "#39d353"),
        (51, 4, "#006d32"), (51, 5, "#26a641"),
    ]
    for w, d, col in real_cells:
        grid[w][d] = col
    stats = {
        "commits": 80,
        "prs": 37,
        "issues": 18,
        "reviews": 14,
        "total_contri": 167,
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
    26-week zoomed view of Jatin's REAL GitHub contributions with physical cracking & breaking destruction:
    Big, bright real GitHub green squares are clearly visible first, then a sharp obsidian-violet
    fracture slices through the rightmost active weeks — cracking the green squares into jagged
    broken halves that jolt, break apart, and tumble downward with gravity.
    """
    p = "bk"
    accent = "#a855f7"
    bright = "#c084fc"
    rng = random.Random(21)

    # Slice to last 26 weeks so real recent contributions are large, bold, and clearly visible
    cols = len(grid)
    if cols < 26:
        view_grid = [[EMPTY_CELL_COLOR] * 7 for _ in range(26 - cols)] + list(grid)
    else:
        view_grid = list(grid[-26:])

    # 26 columns across 820px -> pitch = 31.5px, cell = 24x11px (crisp, bold, unmistakable)
    pitch_x = 31.5
    pitch_y = 13.5
    cw, ch = 24.0, 10.2

    base_cells = []
    broken_pieces = []

    for w in range(26):
        for d in range(7):
            x = w * pitch_x
            y = d * pitch_y
            col = view_grid[w][d]
            is_active = col != EMPTY_CELL_COLOR

            # Destruction hits the rightmost active weeks (w >= 21, i.e., last 5 weeks)
            if w >= 21 and is_active:
                # Cracked dark cavity underneath when the green block breaks away
                base_cells.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="2" '
                    f'fill="#050308" stroke="#26183d" stroke-width="0.8"/>'
                )
                # Intact bright green square stays visible for first ~38% of loop, then cracks & breaks!
                delay = (25 - w) * 0.16 + d * 0.05
                base_cells.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="2" '
                    f'fill="{col}" class="{p}_whole" style="animation-delay:{delay:.2f}s"/>'
                )

                # Two jagged fractured halves of the ACTUAL green square that split & fall with gravity
                drop_l = 42.0 + rng.uniform(8.0, 26.0)
                drop_r = 46.0 + rng.uniform(10.0, 30.0)
                dx_l = -rng.uniform(4.0, 13.0)
                dx_r = rng.uniform(5.0, 15.0)
                rot_l = -rng.randint(18, 48)
                rot_r = rng.randint(22, 56)

                # Left broken half (retains real green color!)
                broken_pieces.append(
                    f'<polygon points="{x:.1f},{y:.1f} {x+cw*0.56:.1f},{y:.1f} {x+cw*0.42:.1f},{y+ch:.1f} {x:.1f},{y+ch:.1f}" '
                    f'fill="{col}" stroke="{bright}" stroke-width="0.6" class="{p}_fall" '
                    f'style="--fx:{dx_l:.1f}px;--fy:{drop_l:.1f}px;--rot:{rot_l}deg;animation-delay:{delay:.2f}s"/>'
                )
                # Right broken half (retains real green color with violet fracture edge!)
                broken_pieces.append(
                    f'<polygon points="{x+cw*0.58:.1f},{y:.1f} {x+cw:.1f},{y:.1f} {x+cw:.1f},{y+ch:.1f} {x+cw*0.44:.1f},{y+ch:.1f}" '
                    f'fill="{col}" stroke="{accent}" stroke-width="0.6" class="{p}_fall" '
                    f'style="--fx:{dx_r:.1f}px;--fy:{drop_r:.1f}px;--rot:{rot_r}deg;animation-delay:{delay+0.04:.2f}s"/>'
                )
            else:
                # Untouched real contribution squares (100% solid, never hidden!)
                base_cells.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="2.2" fill="{col}"/>'
                )

    count_label = (
        f"{stats['total_contri']:,} REAL CONTRIBUTIONS (1Y)"
        if stats["synced"]
        else f"SYNCING @{USERNAME.upper()}"
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 864 184" width="864" height="184" role="img" aria-label="{USERNAME} Real GitHub Contributions Getting Destroyed">
  <defs>
    <linearGradient id="{p}_crackgrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="40%" stop-color="{bright}"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0.2"/>
    </linearGradient>
    <filter id="{p}_gl" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.0" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="{p}_clip">
      <rect x="1.5" y="1.5" width="861" height="181" rx="10"/>
    </clipPath>
  </defs>
  <style>
    .{p}_enter {{ animation: {p}_in 0.50s cubic-bezier(0.22,1,0.36,1) 0.14s both; }}
    .{p}_whole {{ animation: {p}_hide 5.2s ease-in-out infinite; }}
    .{p}_fall {{ transform-box: fill-box; transform-origin: center; animation: {p}_drop 5.2s cubic-bezier(0.45,0,0.85,0.4) infinite; }}
    .{p}_fiss {{ stroke-dasharray: 240; stroke-dashoffset: 240; animation: {p}_slice 5.2s ease-out infinite; }}

    @keyframes {p}_in {{ 0% {{ opacity: 0; transform: translateY(10px); }} 100% {{ opacity: 1; transform: translateY(0); }} }}
    @keyframes {p}_hide {{
      0%, 34% {{ opacity: 1; }}
      38% {{ opacity: 1; transform: translateY(-1px); }}
      40%, 86% {{ opacity: 0; }}
      94%, 100% {{ opacity: 1; }}
    }}
    @keyframes {p}_drop {{
      0%, 37% {{ opacity: 0; transform: translate(0px, 0px) rotate(0deg); }}
      39% {{ opacity: 1; transform: translate(0px, 0px) rotate(0deg); }}
      46% {{ opacity: 1; transform: translate(calc(var(--fx)*0.22), 2px) rotate(calc(var(--rot)*0.2)); }}
      78%, 100% {{ opacity: 0; transform: translate(var(--fx), var(--fy)) rotate(var(--rot)); }}
    }}
    @keyframes {p}_slice {{
      0%, 28% {{ stroke-dashoffset: 240; opacity: 0; }}
      38% {{ stroke-dashoffset: 0; opacity: 1; }}
      58% {{ stroke-dashoffset: 0; opacity: 0.45; }}
      72%, 100% {{ stroke-dashoffset: 0; opacity: 0; }}
    }}
  </style>

  <g class="{p}_enter">
    <rect x="0.75" y="0.75" width="862.5" height="182.5" rx="10" fill="#08060e" stroke="#2f1f4d" stroke-width="1.4"/>

    <g clip-path="url(#{p}_clip)">
      <!-- Real 26-Week GitHub Contribution Grid -->
      <g transform="translate(24, 48)">
        {"".join(base_cells)}
        {"".join(broken_pieces)}
      </g>

      <!-- Sharp obsidian-violet fracture lines cracking through the rightmost active weeks -->
      <g fill="none" stroke-linecap="round" filter="url(#{p}_gl)">
        <path d="M680 148 L718 112 L754 96 L792 64 L838 42" stroke="url(#{p}_crackgrad)" stroke-width="2.0" class="{p}_fiss"/>
        <path d="M718 112 L752 126 L796 144" stroke="{accent}" stroke-width="1.3" class="{p}_fiss" style="animation-delay:0.08s"/>
        <path d="M754 96 L776 62 L808 46" stroke="{bright}" stroke-width="1.15" class="{p}_fiss" style="animation-delay:0.05s"/>
      </g>
    </g>

    <text x="24" y="28" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="11" font-weight="700" fill="#e4e4e7">CONTRIBUTIONS <tspan fill="{accent}">//</tspan> <tspan fill="{bright}" font-weight="600">FRACTURED BY GOTHS</tspan></text>
    <text x="840" y="28" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.5" font-weight="600" fill="#a1a1aa">{count_label}</text>
    <text x="24" y="168" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="9.8" fill="#71717a">last 26 weeks · <tspan fill="#39d353">live github commits</tspan> cracking &amp; breaking apart on the right</text>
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
