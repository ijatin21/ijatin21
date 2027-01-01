#!/usr/bin/env python3
"""
Auto-syncs Jatin Sharma's (@ijatin21) Shadow Monarch // Abyss GitHub profile SVGs
via GitHub GraphQL API, Jira, and Wikimedia Gerrit:
  1. assets/github-grade.svg  — Shadow Monarch S-RANK symmetrical circular grade card
  2. assets/contri-swallow.svg — Scary Gothic Wraith tearing into real 52-week GitHub contributions
Used by both GitHub Actions and live Vercel endpoints (api/grade.py, api/contri.py).
"""
import html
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
    grid = [[EMPTY_CELL_COLOR] * 7 for _ in range(52)]
    stats = {
        "commits": 0,
        "prs": 0,
        "issues": 0,
        "reviews": 0,
        "total_contri": 0,
        "synced": False,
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
    """Shadow Monarch // Abyss symmetrical S-RANK altar with smooth instant circle sweep."""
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
    <style>
      .{p}_l {{ opacity: 0; animation: {p}_sl 0.50s cubic-bezier(0.22,1,0.36,1) forwards; }}
      .{p}_r {{ opacity: 0; animation: {p}_sr 0.50s cubic-bezier(0.22,1,0.36,1) forwards; }}
      .{p}_arc {{
        stroke-dasharray: {circ:.1f};
        stroke-dashoffset: {circ:.1f};
        animation: {p}_sw 1.15s cubic-bezier(0.22,1,0.36,1) 0.14s forwards;
      }}
      .{p}_gpop {{ opacity: 0; animation: {p}_pop 0.45s ease-out 0.24s forwards; }}
      .{p}_orbit {{ animation: {p}_rot 22s linear infinite; }}
      @keyframes {p}_sl {{ from {{ opacity: 0; transform: translateX(-14px); }} to {{ opacity: 1; transform: translateX(0); }} }}
      @keyframes {p}_sr {{ from {{ opacity: 0; transform: translateX(14px); }} to {{ opacity: 1; transform: translateX(0); }} }}
      @keyframes {p}_sw {{ from {{ stroke-dashoffset: {circ:.1f}; }} to {{ stroke-dashoffset: {dash_empty:.1f}; }} }}
      @keyframes {p}_pop {{ from {{ opacity: 0; transform: scale(0.88); }} to {{ opacity: 1; transform: scale(1); }} }}
      @keyframes {p}_rot {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
    </style>
  </defs>

  <rect x="0.75" y="0.75" width="862.5" height="174.5" rx="10" fill="#08060e" stroke="#2b1d45" stroke-width="1.4"/>

  <!-- Left Stats -->
  <g class="{p}_l" style="animation-delay:0.08s">
    <text x="44" y="52" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.5">COMMITS (1Y)</text>
    <text x="44" y="84" font-family="'Playfair Display', Georgia, 'Times New Roman', serif" font-size="31" font-weight="700" font-style="italic" fill="#f5f3ff">{commits_s}</text>
    <line x1="44" y1="96" x2="285" y2="96" stroke="#211636" stroke-width="1"/>
  </g>
  <g class="{p}_l" style="animation-delay:0.18s">
    <text x="44" y="121" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.5">PRS + GERRIT</text>
    <text x="44" y="153" font-family="'Playfair Display', Georgia, 'Times New Roman', serif" font-size="31" font-weight="700" font-style="italic" fill="#f5f3ff">{prs_s}</text>
  </g>

  <!-- Center S-RANK Ring Altar -->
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

  <!-- Right Stats -->
  <g class="{p}_r" style="animation-delay:0.08s">
    <text x="820" y="52" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.5">ISSUES (GH+JIRA)</text>
    <text x="820" y="84" text-anchor="end" font-family="'Playfair Display', Georgia, 'Times New Roman', serif" font-size="31" font-weight="700" font-style="italic" fill="#f5f3ff">{issues_s}</text>
    <line x1="580" y1="96" x2="820" y2="96" stroke="#211636" stroke-width="1"/>
  </g>
  <g class="{p}_r" style="animation-delay:0.18s">
    <text x="820" y="121" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.5">CODE REVIEWS</text>
    <text x="820" y="153" text-anchor="end" font-family="'Playfair Display', Georgia, 'Times New Roman', serif" font-size="31" font-weight="700" font-style="italic" fill="#f5f3ff">{reviews_s}</text>
  </g>
</svg>'''


def render_contri_svg(grid, stats):
    """Shadow Monarch // Abyss scary hooded gothic wraith tearing into real 52-week GitHub contributions."""
    p = "sw"
    accent = "#a855f7"
    eye_color = "#e879f9"
    rng = random.Random(42)

    # Ensure 52 weeks
    cols = len(grid)
    if cols < 52:
        grid = [[EMPTY_CELL_COLOR] * 7 for _ in range(52 - cols)] + list(grid)
    elif cols > 52:
        grid = grid[-52:]

    sockets = []
    cells = []
    debris = []
    wisps = []

    for w in range(52):
        for d in range(7):
            x = w * 15.6
            y = d * 11.2
            col = grid[w][d]
            is_active = col != EMPTY_CELL_COLOR

            if w >= 33:
                sockets.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="10.6" height="8.2" rx="1.6" '
                    f'fill="#040306" stroke="#1e1520" stroke-width="0.65"/>'
                )
                if is_active:
                    dist_from_void = (51 - w) / 18.0
                    delay = dist_from_void * 1.55 + rng.uniform(0.0, 0.42)
                    pull_x = 28.0 + (51 - w) * 1.4 + rng.uniform(0.0, 24.0)
                    pull_y = (42.0 - y) * 0.55 + (rng.random() - 0.3) * 26.0
                    spin = int((rng.random() - 0.5) * 160)

                    cells.append(
                        f'<rect x="{x:.1f}" y="{y:.1f}" width="10.6" height="8.2" rx="1.8" '
                        f'fill="{col}" class="{p}_die" style="animation-delay:{delay:.2f}s"/>'
                    )
                    debris.append(
                        f'<polygon points="{x+1:.1f},{y+1:.1f} {x+7:.1f},{y+1.5:.1f} {x+4.5:.1f},{y+7:.1f}" '
                        f'fill="{accent}" class="{p}_rip" '
                        f'style="--px:{pull_x:.1f}px;--py:{pull_y:.1f}px;--rot:{spin}deg;animation-delay:{delay:.2f}s"/>'
                    )
                    if w >= 37:
                        debris.append(
                            f'<rect x="{x+5.2:.1f}" y="{y+3.2:.1f}" width="4.4" height="3.8" rx="0.6" '
                            f'fill="{eye_color}" class="{p}_rip" '
                            f'style="--px:{pull_x*0.72:.1f}px;--py:{pull_y+16:.1f}px;--rot:{-spin}deg;animation-delay:{delay+0.12:.2f}s"/>'
                        )
                    if rng.random() < 0.5:
                        r_w = 1.2 + rng.uniform(0.0, 1.5)
                        wisps.append(
                            f'<circle cx="{x+5:.1f}" cy="{y+4:.1f}" r="{r_w:.1f}" fill="{accent}" '
                            f'class="{p}_smoke" style="animation-delay:{delay+0.2:.2f}s"/>'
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

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 864 172" width="864" height="172" role="img" aria-label="{USERNAME} Shadow Graph Under Abyssal Goth Destruction">
  <defs>
    <radialGradient id="{p}_void" cx="90%" cy="54%" r="48%">
      <stop offset="0%" stop-color="#010102" stop-opacity="0.98"/>
      <stop offset="48%" stop-color="{accent}" stop-opacity="0.24"/>
      <stop offset="78%" stop-color="{accent}" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#08060e" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{p}_cloak" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#130d18"/>
      <stop offset="55%" stop-color="#07050a"/>
      <stop offset="100%" stop-color="#020103"/>
    </linearGradient>
    <filter id="{p}_gl" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="3.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="{p}_eyegl" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="2.4" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="{p}_clip">
      <rect x="1.5" y="1.5" width="861" height="169" rx="10"/>
    </clipPath>
    <style>
      .{p}_die {{ transform-box: fill-box; transform-origin: center; animation: {p}_shatter 4.6s ease-in-out infinite; }}
      .{p}_rip {{ transform-box: fill-box; transform-origin: center; animation: {p}_drag 4.6s cubic-bezier(0.55,0,0.85,0.35) infinite; }}
      .{p}_smoke {{ animation: {p}_wisp 4.6s ease-out infinite; }}
      .{p}_crack {{ stroke-dasharray: 260; stroke-dashoffset: 260; animation: {p}_fissure 4.6s ease-out infinite; }}
      .{p}_wraith {{ animation: {p}_loom 4.6s ease-in-out infinite; }}
      .{p}_eye {{ animation: {p}_gaze 4.6s ease-in-out infinite; }}
      .{p}_claw {{ animation: {p}_reach 4.6s ease-in-out infinite; }}

      @keyframes {p}_shatter {{
        0%, 14% {{ opacity: 1; transform: translate(0,0) scale(1); }}
        22% {{ transform: translate(-1px, 0.8px) scale(1.04); }}
        26% {{ fill: {accent}; transform: translate(1.2px, -0.8px) scale(0.96); }}
        32% {{ fill: {eye_color}; opacity: 0.95; transform: translate(-1px, 0.5px) scale(0.9); }}
        42%, 86% {{ fill: #050308; opacity: 0; transform: scale(0.4); }}
        100% {{ opacity: 1; transform: scale(1); }}
      }}
      @keyframes {p}_drag {{
        0%, 28% {{ opacity: 0; transform: translate(0, 0) rotate(0deg) scale(1); }}
        36% {{ opacity: 1; transform: translate(3px, -2px) rotate(18deg) scale(1.05); }}
        72%, 100% {{ opacity: 0; transform: translate(var(--px), var(--py)) rotate(var(--rot)) scale(0.15); }}
      }}
      @keyframes {p}_wisp {{
        0%, 34% {{ opacity: 0; transform: translateY(0) scale(0.7); }}
        50% {{ opacity: 0.72; }}
        88%, 100% {{ opacity: 0; transform: translateY(-28px) scale(1.7); }}
      }}
      @keyframes {p}_fissure {{
        0%, 10% {{ stroke-dashoffset: 260; opacity: 0; }}
        34%, 78% {{ stroke-dashoffset: 0; opacity: 0.88; }}
        100% {{ stroke-dashoffset: 260; opacity: 0; }}
      }}
      @keyframes {p}_loom {{
        0%, 100% {{ transform: translate(0, 0); opacity: 0.92; }}
        50% {{ transform: translate(-4px, -2px); opacity: 1; }}
      }}
      @keyframes {p}_gaze {{
        0%, 18%, 100% {{ opacity: 0.45; }}
        35%, 68% {{ opacity: 1; }}
        72% {{ opacity: 0.2; }}
        76% {{ opacity: 0.95; }}
      }}
      @keyframes {p}_reach {{
        0%, 100% {{ transform: translateX(0px); }}
        45% {{ transform: translateX(-11px); }}
      }}
    </style>
  </defs>

  <rect x="0.75" y="0.75" width="862.5" height="170.5" rx="10" fill="#08060e" stroke="#2b1d45" stroke-width="1.4"/>

  <g clip-path="url(#{p}_clip)">
    <rect x="440" y="28" width="424" height="144" fill="url(#{p}_void)"/>

    <g transform="translate(22, 48)">
      {"".join(sockets)}
      {"".join(cells)}
      {"".join(debris)}
      {"".join(wisps)}
    </g>

    <!-- Branching Abyssal Ground Cracks -->
    <g fill="none" stroke-linecap="round">
      <path d="M742 88 L704 82 L668 91 L634 79 L602 86 L576 78" stroke="{accent}" stroke-width="1.6" class="{p}_crack" filter="url(#{p}_gl)"/>
      <path d="M668 91 L648 106 L618 114 L594 110" stroke="{accent}" stroke-width="1.15" class="{p}_crack" style="animation-delay:0.22s"/>
      <path d="M704 82 L678 63 L646 57 L616 62" stroke="{eye_color}" stroke-width="1.0" class="{p}_crack" style="animation-delay:0.35s"/>
      <path d="M726 112 L688 122 L654 118 L628 130" stroke="{accent}" stroke-width="1.1" class="{p}_crack" style="animation-delay:0.42s"/>
    </g>

    <!-- Hooded Gothic Wraith emerging from the right Abyss -->
    <g class="{p}_wraith">
      <path d="M768 172 C754 134, 744 96, 762 56 C776 28, 804 20, 864 16 L864 172 Z" fill="#030205" stroke="{accent}" stroke-opacity="0.4" stroke-width="1.2"/>
      <path d="M754 172 C758 138, 768 108, 782 88 C786 64, 798 44, 818 42 C838 40, 854 58, 860 84 L864 172 Z"
            fill="url(#{p}_cloak)" stroke="{accent}" stroke-opacity="0.45" stroke-width="1"/>
      <ellipse cx="815" cy="76" rx="18" ry="22" fill="#010102"/>
      <g class="{p}_eye" filter="url(#{p}_eyegl)">
        <path d="M803 74 Q808 70 813 74 Q808 76.5 803 74 Z" fill="{eye_color}"/>
        <path d="M819 74 Q824 70 829 74 Q824 76.5 819 74 Z" fill="{eye_color}"/>
      </g>
      <g class="{p}_claw" stroke="{accent}" stroke-opacity="0.65" stroke-width="1.3" fill="#07050b">
        <path d="M778 96 C754 90, 732 82, 706 79 C724 85, 742 93, 762 103 Z"/>
        <path d="M774 106 C748 104, 722 100, 696 102 C718 107, 740 112, 764 115 Z"/>
        <path d="M776 116 C752 120, 728 124, 708 128 C728 127, 748 126, 770 124 Z"/>
      </g>
    </g>
  </g>

  <text x="20" y="27" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.5" font-weight="700" fill="#e4e4e7">SHADOW_GRAPH <tspan fill="{accent}">//</tspan> <tspan fill="{eye_color}" font-weight="600">CLAIMED BY THE ABYSS</tspan></text>
  <text x="844" y="27" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10" fill="#a1a1aa">{count_label}</text>
  <text x="22" y="157" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="9.5" fill="#71717a">status: <tspan fill="#39d353">green streak</tspan> → <tspan fill="{eye_color}">fractured &amp; dragged into the dark</tspan></text>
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
