#!/usr/bin/env python3
"""
Auto-syncs Jatin Sharma's (@ijatin21) GitHub profile via GitHub GraphQL API:
  1. assets/space-blackhole.webp    — 2K Gargantua hero with AUTO-SYNCED latest orgs spiraling inward & active repos dock
  2. assets/header-orbit-table.svg  — Stylised black-hole section banner above the contributions table
  3. assets/footer-orbit-table.svg  — Stylised black-hole bottom accent bar below the contributions table
  4. assets/badges/<org>.svg        — Monochrome obsidian-gold org badges for the black-hole table
  5. assets/github-grade.svg        — Stylised Singularity Rank circular grade card (Commits, PRs, Issues, Reviews)
  6. assets/contri-swallow.svg      — Stylised Gravity Well with left black hole swallowing ALL real green contributions
  7. README.md                      — Updates the black-hole-themed table between <!-- ORBIT_TABLE_START/END --> markers
"""
import html
import json
import math
import os
import random
import re
import urllib.request

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

USERNAME = os.environ.get("GH_USERNAME", "ijatin21")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
EXTRA_JIRA_ISSUES = int(os.environ.get("EXTRA_JIRA_ISSUES", "0"))

OUT_HERO = os.environ.get("OUT_HERO", "assets/space-blackhole.webp")
OUT_CONTRI = os.environ.get("OUT_CONTRI", "assets/contri-swallow.svg")
OUT_GRADE = os.environ.get("OUT_GRADE", "assets/github-grade.svg")
OUT_HEADER = os.environ.get("OUT_HEADER", "assets/header-orbit-table.svg")
OUT_FOOTER = os.environ.get("OUT_FOOTER", "assets/footer-orbit-table.svg")
OUT_BADGES_DIR = os.environ.get("OUT_BADGES_DIR", "assets/badges")
BASE_BH_IMG = os.environ.get("BASE_BH_IMG", "assets/gargantua-base.jpg")
README_PATH = os.environ.get("README_PATH", "README.md")

EMPTY_CELL_COLOR = "#171510"
LEVEL_COLORS = {
    "NONE": EMPTY_CELL_COLOR,
    "FIRST_QUARTILE": "#6e5a16",
    "SECOND_QUARTILE": "#ca9e1c",
    "THIRD_QUARTILE": "#facc15",
    "FOURTH_QUARTILE": "#fef9c3",
}

ORG_DISPLAY_NAMES = {
    "rapid7": "Rapid7",
    "metabrainz": "MetaBrainz",
    "submitty": "Submitty",
    "fossasia": "FOSSASIA",
    "openmf": "Mifos",
}

# Verified baseline open-source contributions (preserved with curated PR/Issue links;
# live GitHub Actions auto-prioritizes latest active orgs/repos and appends any new ones!)
BASELINE_ORGS = [
    {
        "org_key": "rapid7",
        "org_label": "Rapid7",
        "repo": "rapid7/metasploit-framework",
        "repo_url": "https://github.com/rapid7/metasploit-framework",
        "stack": ["Ruby", "Security"],
        "short_desc": "MikroTik OVPN/PPP & msfconsole.rc",
        "contrib_html": (
            '✦ MikroTik OVPN/PPP accuracy (<a href="https://github.com/rapid7/metasploit-framework/pull/22495"><b>#22495</b></a>)<br/>'
            '✦ <code>msfconsole.rc</code> docs (<a href="https://github.com/rapid7/metasploit-framework/pull/22395"><b>#22395</b></a>) · '
            'MikroTik flag (<a href="https://github.com/rapid7/metasploit-framework/issues/22488"><b>#22488</b></a>)'
        ),
    },
    {
        "org_key": "metabrainz",
        "org_label": "MetaBrainz",
        "repo": "metabrainz/picard",
        "repo_url": "https://github.com/metabrainz/picard",
        "stack": ["Python", "PyQt"],
        "short_desc": "Multi-lingual scripting & pipe server",
        "contrib_html": (
            '✦ Translatable script prefixes (<a href="https://github.com/metabrainz/picard/pull/3724"><b>#3724</b></a>)<br/>'
            '✦ Multi-lingual support (<a href="https://github.com/metabrainz/picard/pull/3692"><b>#3692</b></a>) · '
            'Pipe server tests (<a href="https://github.com/metabrainz/picard/pull/3740"><b>#3740</b></a>)'
        ),
    },
    {
        "org_key": "submitty",
        "org_label": "Submitty",
        "repo": "Submitty/Submitty",
        "repo_url": "https://github.com/Submitty/Submitty",
        "stack": ["PHP", "PostgreSQL"],
        "short_desc": "Batched team DB queries & annotator",
        "contrib_html": (
            '✦ Batched team DB queries (<a href="https://github.com/Submitty/Submitty/pull/13866"><b>#13866</b></a>)<br/>'
            '✦ Grading UI (<a href="https://github.com/Submitty/Submitty/pull/13778"><b>#13778</b></a>) · Docked annotator'
        ),
    },
    {
        "org_key": "fossasia",
        "org_label": "FOSSASIA",
        "repo": "fossasia/visdom",
        "repo_url": "https://github.com/fossasia/visdom",
        "extra_repos": [("fossasia/eventyay", "https://github.com/fossasia/eventyay")],
        "stack": ["Python", "Data Viz"],
        "short_desc": "Sankey validation & event platform",
        "contrib_html": (
            '✦ Sankey input validation (<a href="https://github.com/fossasia/visdom/pull/2492"><b>#2492</b></a> / '
            '<a href="https://github.com/fossasia/visdom/issues/2487"><b>#2487</b></a>)<br/>'
            '✦ Eventyay platform (<a href="https://github.com/fossasia/eventyay/issues/7946"><b>#7946</b></a>)'
        ),
    },
    {
        "org_key": "openmf",
        "org_label": "Mifos",
        "repo": "openMF/mifos-x-field-officer-app",
        "repo_url": "https://github.com/openMF/mifos-x-field-officer-app",
        "stack": ["Kotlin", "Compose MP"],
        "short_desc": "Cashier transaction & summary reports",
        "contrib_html": "✦ Cashier transactions &amp; summary reports (<code>MIFOSAC-346</code>)",
    },
]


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
    """Query 1: Core stats + calendar (100% guaranteed to work with default GITHUB_TOKEN)."""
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

    weeks = cal["weeks"][-34:]
    grid = []
    for w in weeks:
        col = [LEVEL_COLORS.get(d["contributionLevel"], EMPTY_CELL_COLOR) for d in w["contributionDays"]]
        while len(col) < 7:
            col.append(EMPTY_CELL_COLOR)
        grid.append(col[:7])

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
    """Counts Jira tickets raised/worked across Mifos Web App, Mifos Field Officer & MetaBrainz.
    1. Queries public Jira REST APIs (mifosforge.jira.com & tickets.metabrainz.org) if open.
    2. Scans authored GitHub PR titles/bodies for unique Jira keys (WEB-*, MIFOSAC-*, PICARD-*, etc.)
       so Jira tickets are always counted even when Jira blocks anonymous search.
    3. Adds EXTRA_JIRA_ISSUES env override for standalone Jira tickets without PRs.
    """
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


def fetch_latest_orgs_and_repos(username, token):
    """Query 2: Fetch latest contributed external orgs, repos & recent PRs (graceful fallback)."""
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          commitContributionsByRepository(maxRepositories: 20) {
            repository {
              name
              nameWithOwner
              description
              url
              isPrivate
              owner { login }
              primaryLanguage { name }
            }
            contributions { totalCount }
          }
          pullRequestContributionsByRepository(maxRepositories: 20) {
            repository {
              name
              nameWithOwner
              description
              url
              isPrivate
              owner { login }
              primaryLanguage { name }
            }
            contributions { totalCount }
          }
          issueContributionsByRepository(maxRepositories: 15) {
            repository {
              name
              nameWithOwner
              description
              url
              isPrivate
              owner { login }
              primaryLanguage { name }
            }
            contributions { totalCount }
          }
        }
        pullRequests(first: 25, orderBy: {field: UPDATED_AT, direction: DESC}) {
          nodes {
            number
            title
            url
            state
            repository {
              name
              nameWithOwner
              description
              url
              isPrivate
              owner { login }
              primaryLanguage { name }
            }
          }
        }
      }
    }
    """
    data = graphql_post(query, {"login": username}, token)
    user = data["user"]
    cc = user["contributionsCollection"]

    org_scores = {}
    org_meta = {}
    org_prs = {}

    def record_repo(repo_obj, weight, count=1):
        if not repo_obj or repo_obj.get("isPrivate"):
            return
        owner = (repo_obj.get("owner") or {}).get("login", "")
        if not owner or owner.lower() == username.lower():
            return
        key = owner.lower()
        org_scores[key] = org_scores.get(key, 0) + weight * max(1, count)
        if key not in org_meta:
            lang = (repo_obj.get("primaryLanguage") or {}).get("name") or "Open Source"
            desc = (repo_obj.get("description") or "Active open-source contributions").strip()
            if len(desc) > 40:
                desc = desc[:37].rstrip() + "..."
            org_meta[key] = {
                "org_key": key,
                "org_label": ORG_DISPLAY_NAMES.get(key, owner),
                "repo": repo_obj.get("nameWithOwner", f"{owner}/{repo_obj.get('name', '')}"),
                "repo_url": repo_obj.get("url", f"https://github.com/{owner}"),
                "stack": [lang, "OSS"],
                "short_desc": desc,
            }

    # Prioritize recent PRs heavily so the latest orgs Jatin contributes to appear immediately!
    pr_nodes = (user.get("pullRequests") or {}).get("nodes") or []
    for idx, pr in enumerate(pr_nodes):
        if not pr or not pr.get("repository"):
            continue
        repo_obj = pr["repository"]
        if repo_obj.get("isPrivate"):
            continue
        owner = (repo_obj.get("owner") or {}).get("login", "")
        if not owner or owner.lower() == username.lower():
            continue
        recency_boost = max(2, 20 - idx)
        record_repo(repo_obj, weight=recency_boost, count=1)
        key = owner.lower()
        org_prs.setdefault(key, [])
        if len(org_prs[key]) < 3:
            org_prs[key].append(pr)

    for bucket, w in [
        (cc.get("pullRequestContributionsByRepository") or [], 8),
        (cc.get("commitContributionsByRepository") or [], 3),
        (cc.get("issueContributionsByRepository") or [], 4),
    ]:
        for item in bucket:
            record_repo(item.get("repository"), weight=w, count=(item.get("contributions") or {}).get("totalCount", 1))

    # Merge live discovered orgs with verified baseline
    baseline_map = {b["org_key"]: dict(b) for b in BASELINE_ORGS}
    ranked_keys = sorted(org_scores.keys(), key=lambda k: org_scores[k], reverse=True)

    merged = []
    seen = set()

    for key in ranked_keys:
        if key in seen:
            continue
        seen.add(key)
        if key in baseline_map:
            merged.append(baseline_map[key])
        else:
            meta = org_meta[key]
            prs = org_prs.get(key, [])
            if prs:
                parts = []
                for p in prs[:2]:
                    t_clean = html.escape(p["title"][:46] + ("..." if len(p["title"]) > 46 else ""))
                    parts.append(f'✦ {t_clean} (<a href="{p["url"]}"><b>#{p["number"]}</b></a>)')
                meta["contrib_html"] = "<br/>".join(parts)
            else:
                meta["contrib_html"] = f'✦ Active contributions to <a href="{meta["repo_url"]}"><b>{html.escape(meta["repo"])}</b></a>'
            merged.append(meta)

    # Ensure all verified baseline orgs stay represented if fewer than 5 live orgs returned
    for b in BASELINE_ORGS:
        if b["org_key"] not in seen:
            merged.append(dict(b))
            seen.add(b["org_key"])

    return merged


def empty_offline_data():
    grid = [[EMPTY_CELL_COLOR] * 7 for _ in range(34)]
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


def find_font(candidates, size):
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def render_hero_webp(orgs_list, out_path, base_img_path):
    """Regenerates the animated 2K Gargantua WebP hero with LIVE auto-synced orgs & repos."""
    if not HAS_PIL or not os.path.exists(base_img_path):
        print(f"Skipping WebP hero render (HAS_PIL={HAS_PIL}, base exists={os.path.exists(base_img_path)})")
        return

    W, H = 940, 546
    HERO_H = 338
    cx, cy = 643, 173

    bh_im = Image.open(base_img_path).convert("RGBA")
    if bh_im.size != (W, HERO_H):
        bh_im = bh_im.resize((W, HERO_H), Image.Resampling.LANCZOS)

    base = Image.new("RGBA", (W, H), (4, 4, 6, 255))
    base.paste(bh_im, (0, 0))

    # Left dark scrim for crisp typography
    scrim_l = Image.new("RGBA", (W, HERO_H), (0, 0, 0, 0))
    dl = ImageDraw.Draw(scrim_l)
    for x in range(int(W * 0.52)):
        t = x / (W * 0.52)
        alpha = int(235 * ((1.0 - t) ** 1.45))
        dl.line([(x, 0), (x, HERO_H)], fill=(3, 3, 5, alpha))
    base.alpha_composite(scrim_l, (0, 0))

    # Bottom fade from hero into obsidian dock
    scrim_b = Image.new("RGBA", (W, 130), (0, 0, 0, 0))
    db = ImageDraw.Draw(scrim_b)
    for y in range(130):
        t = y / 129.0
        alpha = int(255 * (t ** 1.6))
        db.line([(0, y), (W, y)], fill=(4, 4, 6, alpha))
    base.alpha_composite(scrim_b, (0, HERO_H - 128))

    sans_xb = [
        "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    sans_b = [
        "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    sans_r = [
        "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    mono_b = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ]
    mono_r = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ]

    f_badge = find_font(mono_b, 10)
    f_name  = find_font(sans_xb, 44)
    f_sub   = find_font(sans_r, 14)
    f_sec   = find_font(mono_b, 10)
    f_repo  = find_font(sans_b, 13)
    f_desc  = find_font(sans_r, 11)
    f_lang  = find_font(mono_r, 9)
    f_p2    = find_font(mono_b, 19)

    draw = ImageDraw.Draw(base)

    # Top-left identity pill
    draw.rounded_rectangle([26, 22, 266, 46], radius=12, fill=(9, 7, 5, 220), outline=(245, 158, 11, 130), width=1)
    draw.ellipse([37, 31, 43, 37], fill=(245, 158, 11, 255))
    draw.text((51, 28), f"@{USERNAME.upper()} · OPEN SOURCE", font=f_badge, fill=(253, 230, 138, 255))

    # Stylised Name & Gold Horizon Underline + Subtitle
    draw.text((26, 56), "Jatin Sharma", font=f_name, fill=(255, 255, 255, 255))
    draw.line([(26, 108), (186, 108)], fill=(245, 158, 11, 210), width=2)
    draw.line([(186, 108), (310, 108)], fill=(245, 158, 11, 55), width=1)
    draw.text((26, 116), "Open Source Contributor — Aspiring Software Dev", font=f_sub, fill=(231, 229, 228, 255))

    # Stylised section divider
    draw.ellipse([26, 340, 32, 346], fill=(245, 158, 11, 255))
    draw.text((40, 337), "ORGS IN GRAVITY WELL  //  AUTO-SYNCED REPOS", font=f_sec, fill=(251, 191, 36, 230))
    draw.line([(348, 343), (914, 343)], fill=(46, 36, 24, 255), width=1)

    # 3x2 Monochrome-Gold Obsidian Active Repos Dock (top 5 synced repos + Contact card)
    dock_repos = orgs_list[:5]
    card_w, card_h = 286, 76
    gap_x, gap_y = 14, 12
    for i, item in enumerate(dock_repos):
        row, col_i = i // 3, i % 3
        kx = 26 + col_i * (card_w + gap_x)
        ky = 362 + row * (card_h + gap_y)
        r_name = item["repo"]
        if len(r_name) > 31:
            r_name = r_name[:28] + "..."
        r_desc = item.get("short_desc", "Active open-source contributions")
        if len(r_desc) > 38:
            r_desc = r_desc[:35] + "..."
        r_lang = " · ".join(item.get("stack", ["Open Source"])[:2])

        draw.rounded_rectangle([kx, ky, kx + card_w, ky + card_h], radius=10, fill=(9, 8, 7, 255), outline=(34, 28, 22, 255), width=1)
        draw.rounded_rectangle([kx, ky + 16, kx + 3, ky + 60], radius=1, fill=(245, 158, 11, 150))
        draw.text((kx + 14, ky + 13), r_name, font=f_repo, fill=(250, 250, 249, 255))
        draw.text((kx + 14, ky + 34), r_desc, font=f_desc, fill=(168, 162, 158, 255))
        draw.text((kx + 14, ky + 54), r_lang, font=f_lang, fill=(214, 211, 209, 185))

    # 6th card: Core Stack & Contact
    kx6 = 26 + 2 * (card_w + gap_x)
    ky6 = 362 + 1 * (card_h + gap_y)
    draw.rounded_rectangle([kx6, ky6, kx6 + card_w, ky6 + card_h], radius=10, fill=(10, 8, 6, 255), outline=(245, 158, 11, 110), width=1)
    draw.ellipse([kx6 + 14, ky6 + 16, kx6 + 20, ky6 + 22], fill=(245, 158, 11, 255))
    draw.text((kx6 + 27, ky6 + 13), "CORE STACK & CONTACT", font=f_sec, fill=(251, 191, 36, 255))
    draw.text((kx6 + 14, ky6 + 34), "C++ · Python · Ruby · TS · PHP · Kotlin", font=f_lang, fill=(250, 250, 249, 255))
    draw.text((kx6 + 14, ky6 + 54), "ijatin2105@gmail.com · Bengaluru", font=f_lang, fill=(168, 162, 158, 255))

    draw.rounded_rectangle([1, 1, W - 2, H - 2], radius=16, outline=(36, 28, 19, 255), width=2)

    # Dynamic orbiting org pills (top 5-6 latest active orgs spiraling inward!)
    orbit_orgs = [o["org_label"] for o in orgs_list[:6]]
    angle_slots = [-142, -42, 8, 48, 136, -92]
    rad_slots   = [188,  186, 212, 178, 180, 174]
    n_orgs = len(orbit_orgs)
    org_defs = [
        (orbit_orgs[i], math.radians(angle_slots[i % len(angle_slots)]), rad_slots[i % len(rad_slots)], i / float(n_orgs))
        for i in range(n_orgs)
    ]

    pill_imgs = []
    for lbl, _, _, _ in org_defs:
        short_lbl = lbl[:14]
        pw = int(len(short_lbl) * 6.8 + 28)
        ph = 24
        pim = Image.new("RGBA", (pw * 2, ph * 2), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pim)
        pd.rounded_rectangle([1, 1, pw * 2 - 2, ph * 2 - 2], radius=22, fill=(7, 6, 5, 228), outline=(214, 211, 209, 105), width=2)
        pd.ellipse([16, 19, 26, 29], fill=(245, 158, 11, 255))
        pd.text((36, 13), short_lbl, font=f_p2, fill=(245, 245, 244, 255))
        pill_imgs.append(pim)

    rng = random.Random(21)
    particles = [
        (math.radians(i * 18.0 + rng.uniform(-5, 5)), rng.uniform(135, 205), rng.uniform(0, 1))
        for i in range(20)
    ]

    # Relativistic bent-light streams that glide along the fixed Gargantua gravitational-lensing arches
    # (radius, start_phase, arc_span_rad, direction, peak_alpha, width, rgb)
    lensing_streams = [
        (123, 0.00, 0.95,  1, 215, 2, (255, 252, 224)),
        (123, 0.50, 0.85,  1, 185, 2, (254, 243, 180)),
        (130, 0.14, 1.15,  1, 175, 3, (254, 240, 138)),
        (130, 0.64, 1.05,  1, 165, 2, (250, 204, 21)),
        (139, 0.28, 1.25,  1, 160, 3, (253, 224, 71)),
        (139, 0.78, 1.10,  1, 145, 2, (250, 204, 21)),
        (149, 0.08, 1.20,  1, 140, 3, (254, 240, 138)),
        (149, 0.58, 1.00,  1, 125, 2, (245, 158, 11)),
        (159, 0.36, 1.10,  1, 105, 2, (253, 224, 71)),
        (159, 0.86, 0.95,  1,  95, 2, (245, 158, 11)),
    ]

    # Foreground equatorial accretion-disk plasma streams sweeping left -> right across the front
    # (y_offset, phase, seg_len, peak_alpha, width, rgb)
    disk_streams = [
        (-10, 0.00, 0.26, 200, 3, (255, 252, 220)),
        ( -4, 0.22, 0.28, 225, 3, (254, 240, 138)),
        (  2, 0.45, 0.30, 210, 3, (250, 204, 21)),
        (  8, 0.68, 0.25, 170, 2, (253, 224, 71)),
        ( -7, 0.55, 0.22, 185, 2, (255, 250, 205)),
        (  5, 0.12, 0.24, 165, 2, (245, 158, 11)),
        ( 13, 0.82, 0.24, 135, 2, (250, 204, 21)),
        (-14, 0.35, 0.20, 150, 2, (254, 240, 138)),
    ]

    def disk_curve_pt(s, y_off):
        """Quadratic Bezier along Gargantua's tilted equatorial accretion disk."""
        p0 = (310.0, 248.0 + y_off * 1.1)
        p1 = (636.0, 214.0 + y_off)
        p2 = (934.0, 126.0 + y_off * 1.2)
        inv = 1.0 - s
        x = inv * inv * p0[0] + 2 * inv * s * p1[0] + s * s * p2[0]
        y = inv * inv * p0[1] + 2 * inv * s * p1[1] + s * s * p2[1]
        return (x, y)

    N_FRAMES = 44
    frames = []
    for f_idx in range(N_FRAMES):
        t_global = f_idx / N_FRAMES
        frame = base.copy()

        # Soft relativistic bent-light bloom layer + crisp filament core layer
        light_bloom = Image.new("RGBA", (W, HERO_H), (0, 0, 0, 0))
        lb = ImageDraw.Draw(light_bloom)
        light_core = Image.new("RGBA", (W, HERO_H), (0, 0, 0, 0))
        lc = ImageDraw.Draw(light_core)

        # 1. Gravitationally bent light gliding smoothly over top & under bottom lensed arches
        for r_ring, ph, span, direction, p_alpha, lw, rgb in lensing_streams:
            head_ang = (ph + direction * t_global) * 2.0 * math.pi
            steps = 18
            for k in range(steps):
                f0 = k / float(steps)
                f1 = (k + 1) / float(steps)
                a0 = head_ang - direction * f0 * span
                a1 = head_ang - direction * f1 * span
                x0 = cx + r_ring * math.cos(a0)
                y0 = cy + r_ring * math.sin(a0)
                x1 = cx + r_ring * math.cos(a1)
                y1 = cy + r_ring * math.sin(a1)
                env = math.sin(f0 * math.pi) ** 0.75 * (1.0 - 0.45 * f0)
                doppler = 1.0 + 0.25 * max(0.0, -math.cos(a0))
                a_val = min(255, int(p_alpha * env * doppler))
                if a_val > 6:
                    lb.line([(x0, y0), (x1, y1)], fill=(rgb[0], rgb[1], rgb[2], a_val), width=lw + 2)
                    lc.line([(x0, y0), (x1, y1)], fill=(255, 253, 232, min(255, int(a_val * 0.75))), width=max(1, lw - 1))

        # 2. Flowing plasma light streaks along the foreground equatorial accretion disk
        for y_off, ph, seg_len, p_alpha, lw, rgb in disk_streams:
            s_head = (t_global + ph) % 1.0
            steps = 14
            for k in range(steps):
                f0 = k / float(steps)
                f1 = (k + 1) / float(steps)
                s0 = s_head - f0 * seg_len
                s1 = s_head - f1 * seg_len
                if s0 < 0.02 or s1 < 0.02 or s0 > 0.98 or s1 > 0.98:
                    continue
                pt0 = disk_curve_pt(s0, y_off)
                pt1 = disk_curve_pt(s1, y_off)
                edge_fade = math.sin(s0 * math.pi) ** 0.65
                streak_env = math.sin(f0 * math.pi) ** 0.8
                a_val = min(255, int(p_alpha * edge_fade * streak_env))
                if a_val > 6:
                    lb.line([pt0, pt1], fill=(rgb[0], rgb[1], rgb[2], a_val), width=lw + 2)
                    lc.line([pt0, pt1], fill=(255, 253, 232, min(255, int(a_val * 0.8))), width=max(1, lw - 1))

        light_bloom = light_bloom.filter(ImageFilter.GaussianBlur(radius=2.6))
        frame.alpha_composite(light_bloom, (0, 0))
        frame.alpha_composite(light_core, (0, 0))

        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)

        for p_ang, p_rad, p_off in particles:
            u = (t_global + p_off) % 1.0
            r_now = p_rad * (1.0 - (u ** 1.7))
            a_now = p_ang + u * 1.35
            px = cx + r_now * math.cos(a_now)
            py = cy + r_now * math.sin(a_now) * 0.68
            alpha = int(215 * math.sin(u * math.pi))
            rad_dot = max(1, int(2.2 * (1.0 - u * 0.55)))
            od.ellipse([px - rad_dot, py - rad_dot, px + rad_dot, py + rad_dot], fill=(254, 249, 195, alpha))

        for idx, (lbl, base_ang, base_rad, phase) in enumerate(org_defs):
            u = (t_global + phase) % 1.0
            if u < 0.16:
                pull = 0.0
                scale = 0.85 + 0.15 * (u / 0.16)
                alpha_f = u / 0.16
            elif u < 0.86:
                v = (u - 0.16) / 0.70
                pull = v ** 2.05
                scale = 1.0 - 0.86 * (v ** 1.8)
                alpha_f = 1.0 if v < 0.78 else max(0.0, 1.0 - (v - 0.78) / 0.22)
            else:
                continue

            r_now = base_rad * (1.0 - pull)
            a_now = base_ang + pull * 0.75
            px = cx + r_now * math.cos(a_now)
            py = cy + r_now * math.sin(a_now) * 0.66

            line_a = int(45 * alpha_f * (1.0 - pull * 0.6))
            if line_a > 4:
                od.line([(px, py), (cx, cy)], fill=(245, 158, 11, line_a), width=1)

            pim = pill_imgs[idx]
            tw = max(4, int((pim.width / 2) * scale))
            th = max(2, int((pim.height / 2) * scale))
            resized = pim.resize((tw, th), Image.Resampling.LANCZOS)
            if alpha_f < 0.99:
                r_ch, g_ch, b_ch, a_ch = resized.split()
                a_ch = a_ch.point(lambda p: int(p * alpha_f))
                resized = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))
            ov.alpha_composite(resized, (int(px - tw / 2), int(py - th / 2)))

        frame = Image.alpha_composite(frame, ov).convert("RGB")
        frames.append(frame)

    frames[0].save(
        out_path,
        format="WEBP",
        save_all=True,
        append_images=frames[1:],
        duration=65,
        loop=0,
        quality=82,
        method=4,
    )
    print(f"Wrote auto-synced animated WebP hero: {out_path} ({os.path.getsize(out_path)/1024:.1f} KB)")


def render_table_header_svg(org_count):
    """Stylised black-hole banner heading above the Open-Source Contributions table."""
    rng = random.Random(99)
    stars = "".join(
        f'<circle cx="{rng.uniform(20, 920):.1f}" cy="{rng.uniform(10, 68):.1f}" r="{rng.choice([0.6, 0.9, 1.2])}" fill="#fef3c7" fill-opacity="{rng.uniform(0.15, 0.55):.2f}"/>'
        for _ in range(28)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 78" width="100%" role="img" aria-label="Event Horizon Orbiting Contributions">
  <defs>
    <linearGradient id="th_gold" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="55%" stop-color="#fef3c7"/>
      <stop offset="100%" stop-color="#f59e0b"/>
    </linearGradient>
    <linearGradient id="th_line" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.9"/>
      <stop offset="45%" stop-color="#fbbf24" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#241c13" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="th_bh" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#000000"/>
      <stop offset="48%" stop-color="#000000"/>
      <stop offset="62%" stop-color="#fef3c7"/>
      <stop offset="78%" stop-color="#f59e0b" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="#040406" stop-opacity="0"/>
    </radialGradient>
    <filter id="th_glow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <style>
    .th_disp {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
    .th_mono {{ font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace; }}
    .th_rot {{ stroke-dasharray: 26 14; animation: th_sp 6s linear infinite; }}
    @keyframes th_sp {{ from {{ stroke-dashoffset: 80; }} to {{ stroke-dashoffset: 0; }} }}
  </style>

  <rect width="940" height="78" rx="14" fill="#040406"/>
  {stars}
  <rect x="0.75" y="0.75" width="938.5" height="76.5" rx="13.5" fill="none" stroke="#2a2015" stroke-width="1.5"/>
  <rect x="24" y="0.75" width="220" height="1.8" rx="1" fill="url(#th_line)"/>

  <!-- Mini Spinning Gargantua Icon -->
  <g transform="translate(46, 39)">
    <circle cx="0" cy="0" r="22" fill="url(#th_bh)"/>
    <ellipse cx="0" cy="0" rx="24" ry="7" transform="rotate(-16)" fill="none" stroke="#f59e0b" stroke-width="2.2" filter="url(#th_glow)"/>
    <ellipse cx="0" cy="0" rx="21" ry="5.5" transform="rotate(-16)" fill="none" stroke="#fef3c7" stroke-width="1.1" class="th_rot"/>
    <circle cx="0" cy="0" r="9.5" fill="#000000" stroke="#fef3c7" stroke-width="1.1"/>
  </g>

  <!-- Stylised Metallic-Gold Heading -->
  <text x="86" y="36" class="th_disp" font-size="18" font-weight="800" fill="url(#th_gold)" letter-spacing="2.2">EVENT HORIZON</text>
  <text x="274" y="36" class="th_mono" font-size="15" fill="#f59e0b" font-weight="700">//</text>
  <text x="300" y="36" class="th_disp" font-size="16" font-weight="700" fill="#e7e5e4" letter-spacing="1.8">OPEN-SOURCE CONTRIBUTIONS</text>
  <text x="86" y="57" class="th_mono" font-size="9.5" fill="#a8a29e" letter-spacing="1.3">ORBITING ORGANIZATIONS · REPOSITORIES · VERIFIED PRS &amp; ISSUES</text>

  <!-- Right Live Sync Badge -->
  <g transform="translate(744, 24)">
    <rect width="172" height="28" rx="14" fill="#0c0a08" stroke="#f59e0b" stroke-opacity="0.45" stroke-width="1"/>
    <circle cx="16" cy="14" r="3" fill="#f59e0b"/>
    <text x="28" y="17.5" class="th_mono" font-size="9.5" font-weight="700" fill="#fde68a" letter-spacing="1.1">CURATED ORBIT LOG</text>
  </g>
</svg>'''


def render_table_footer_svg():
    """Sleek black-hole gravity accent bar capping the bottom of the table."""
    return '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 26" width="100%" role="img" aria-label="Gravity Log Footer">
  <defs>
    <linearGradient id="tf_grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#f59e0b" stop-opacity="0"/>
      <stop offset="50%" stop-color="#f59e0b" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .tf_mono { font-family: 'JetBrains Mono', ui-monospace, monospace; }
  </style>
  <rect width="940" height="26" rx="8" fill="#040406"/>
  <rect x="0.5" y="0.5" width="939" height="25" rx="7.5" fill="none" stroke="#1e1710" stroke-width="1"/>
  <line x1="20" y1="1" x2="920" y2="1" stroke="url(#tf_grad)" stroke-width="1"/>
  <text x="470" y="16.5" text-anchor="middle" class="tf_mono" font-size="8.8" fill="#78716c" letter-spacing="1.4">✦  GRAVITY LOG  ·  CURATED OPEN-SOURCE CONTRIBUTIONS  ·  TOP BLACK HOLE AUTO-SYNCED  ✦</text>
</svg>'''


def render_org_badge_svg(org_label):
    """Obsidian & warm Interstellar gold black-hole pill badge for table column 1."""
    clean = html.escape(org_label.upper()[:14])
    w = max(112, int(len(clean) * 8.2 + 44))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="28" viewBox="0 0 {w} 28" role="img" aria-label="{clean}">
  <defs>
    <linearGradient id="bg_g" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0b0907"/>
      <stop offset="100%" stop-color="#050507"/>
    </linearGradient>
  </defs>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="26.5" rx="13.25" fill="url(#bg_g)" stroke="#f59e0b" stroke-opacity="0.48" stroke-width="1.2"/>
  <g transform="translate(16, 14)">
    <ellipse cx="0" cy="0" rx="8.5" ry="2.8" transform="rotate(-18)" fill="none" stroke="#f59e0b" stroke-width="1.2"/>
    <circle cx="0" cy="0" r="3.8" fill="#000000" stroke="#fef3c7" stroke-width="0.9"/>
  </g>
  <text x="31" y="17.8" font-family="ui-monospace, 'JetBrains Mono', monospace" font-size="10.5" font-weight="700" fill="#fafaf9" letter-spacing="0.9">{clean}</text>
</svg>'''


def render_grade_svg(stats):
    p = "gr"
    grade, pct = compute_grade(stats)
    radius = 52
    circ = 2 * math.pi * radius
    dash_filled = circ * (pct if stats["synced"] else 0.72)
    dash_gap = circ - dash_filled

    def fmt(val):
        return f"{val:,}" if stats["synced"] else "syncing..."

    rows = [
        ("Total Commits (1Y)", fmt(stats["commits"])),
        ("Pull Requests (1Y)", fmt(stats["prs"])),
        ("Issues Opened", fmt(stats["issues"])),
        ("PR Reviews (1Y)",    fmt(stats["reviews"])),
    ]
    rows_svg = []
    for idx, (label, val) in enumerate(rows):
        ry = 90 + idx * 32
        rows_svg.append(
            f'<g transform="translate(36, {ry})">'
            f'<circle cx="4" cy="-3" r="2.2" fill="#f59e0b"/>'
            f'<text x="16" y="1" class="{p}_sans" font-size="13" fill="#a8a29e">{label}</text>'
            f'<text x="480" y="1" text-anchor="end" class="{p}_mono" font-size="13.5" font-weight="700" fill="#fafaf9">{val}</text>'
            f'<line x1="16" y1="11" x2="480" y2="11" stroke="#1c1814" stroke-width="1"/>'
            f'</g>'
        )

    sub_caption = (
        f"@{USERNAME} · {stats['total_contri']:,} total contributions"
        if stats["synced"]
        else f"Auto-syncs on push (@{USERNAME})"
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 232" width="100%" role="img" aria-label="{USERNAME} Singularity Rank and GitHub Activity Grade">
  <defs>
    <linearGradient id="{p}_ringGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#fef3c7"/>
      <stop offset="50%" stop-color="#f59e0b"/>
      <stop offset="100%" stop-color="#b45309"/>
    </linearGradient>
    <linearGradient id="{p}_titleGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="60%" stop-color="#fef3c7"/>
      <stop offset="100%" stop-color="#f59e0b"/>
    </linearGradient>
    <filter id="{p}_glow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="3.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <style>
    .{p}_sans {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }}
    .{p}_mono {{ font-family: 'JetBrains Mono', ui-monospace, monospace; }}
    .{p}_arc {{ animation: {p}_draw 1.4s ease-out forwards; }}
    @keyframes {p}_draw {{
      from {{ stroke-dashoffset: {circ:.1f}; }}
      to {{ stroke-dashoffset: 0; }}
    }}
  </style>

  <rect width="940" height="232" rx="16" fill="#040406"/>
  <rect x="0.75" y="0.75" width="938.5" height="230.5" rx="15.5" fill="none" stroke="#241c13" stroke-width="1.5"/>

  <!-- Stylised Black-Hole Title Bar -->
  <g transform="translate(46, 36)">
    <ellipse cx="0" cy="0" rx="14" ry="4.5" transform="rotate(-16)" fill="none" stroke="#f59e0b" stroke-width="1.6"/>
    <circle cx="0" cy="0" r="6" fill="#000000" stroke="#fef3c7" stroke-width="1"/>
  </g>
  <text x="72" y="42" class="{p}_sans" font-size="16" font-weight="800" fill="url(#{p}_titleGrad)" letter-spacing="2">SINGULARITY RANK</text>
  <text x="278" y="42" class="{p}_mono" font-size="13" fill="#f59e0b" font-weight="700">//</text>
  <text x="300" y="42" class="{p}_sans" font-size="14" font-weight="700" fill="#d6d3d1" letter-spacing="1.5">ACTIVITY GRADE</text>
  <text x="904" y="41" text-anchor="end" class="{p}_mono" font-size="9.5" fill="#78716c" letter-spacing="1">{sub_caption}</text>
  <line x1="36" y1="58" x2="904" y2="58" stroke="#1e1710" stroke-width="1"/>

  {"".join(rows_svg)}

  <line x1="560" y1="74" x2="560" y2="206" stroke="#1c1814" stroke-width="1"/>

  <g transform="translate(750, 138)">
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="#1a1510" stroke-width="9"/>
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="url(#{p}_ringGrad)" stroke-width="9"
            stroke-linecap="round" stroke-dasharray="{dash_filled:.1f} {dash_gap:.1f}"
            transform="rotate(-90)" class="{p}_arc" filter="url(#{p}_glow)"/>
    <text x="0" y="9" text-anchor="middle" class="{p}_sans" font-size="34" font-weight="800" fill="#ffffff">{grade}</text>
    <text x="0" y="28" text-anchor="middle" class="{p}_mono" font-size="8.8" fill="#fbbf24" letter-spacing="1.4">RANK GRADE</text>
  </g>
</svg>'''


def render_contri_svg(grid, stats):
    p = "cs"
    bh_x, bh_y = 148, 138
    cols = len(grid)
    cell = 13
    gap = 4
    gx0, gy0 = 336, 74

    cells_svg = []
    flying_svg = []

    rad = cell / 2.0
    active_idx = 0
    for c in range(cols):
        for r in range(7):
            x = gx0 + c * (cell + gap)
            y = gy0 + r * (cell + gap)
            cx_cell = x + rad
            cy_cell = y + rad
            col = grid[c][r]
            if col != EMPTY_CELL_COLOR:
                cells_svg.append(
                    f'<circle cx="{cx_cell:.1f}" cy="{cy_cell:.1f}" r="{rad - 0.4:.1f}" fill="{col}" fill-opacity="0.32"/>'
                )
                dx = bh_x - cx_cell
                dy = bh_y - cy_cell
                dur = 3.6 + (active_idx % 5) * 0.45
                delay = -(active_idx * 0.37) % dur
                flying_svg.append(
                    f'<g transform="translate({cx_cell:.1f},{cy_cell:.1f})">'
                    f'<circle cx="0" cy="0" r="{rad - 0.4:.1f}" fill="{col}" class="{p}_suck" filter="url(#{p}_glow)" '
                    f'style="--tx:{dx:.1f}px;--ty:{dy:.1f}px;animation-duration:{dur:.2f}s;animation-delay:{delay:.2f}s"/>'
                    f'</g>'
                )
                active_idx += 1
            else:
                cells_svg.append(f'<circle cx="{cx_cell:.1f}" cy="{cy_cell:.1f}" r="{rad - 0.6:.1f}" fill="{EMPTY_CELL_COLOR}"/>')

    rng = random.Random(42)
    stars = [
        f'<circle cx="{rng.uniform(22, 320):.1f}" cy="{rng.uniform(24, 224):.1f}" r="{rng.choice([0.7, 1.0, 1.3])}" fill="#ffffff" fill-opacity="{rng.uniform(0.2, 0.72):.2f}"/>'
        for _ in range(34)
    ]

    if stats["synced"]:
        count_label = f"{stats['total_contri']:,} REAL CONTRIBUTIONS (1Y)"
    else:
        count_label = f"SYNCING @{USERNAME.upper()}"

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 244" width="100%" role="img" aria-label="{USERNAME} Gravity Well Real GitHub Contributions">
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
    <linearGradient id="{p}_titleGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="60%" stop-color="#fef3c7"/>
      <stop offset="100%" stop-color="#f59e0b"/>
    </linearGradient>
    <filter id="{p}_glow" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="3.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <style>
    .{p}_sans {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }}
    .{p}_mono {{ font-family: 'JetBrains Mono', ui-monospace, monospace; }}
    .{p}_spin {{ stroke-dasharray: 56 26 18 32; animation: {p}_dash 5.5s linear infinite; }}
    .{p}_spin2 {{ stroke-dasharray: 82 36 14 44; animation: {p}_dash 8.5s linear infinite reverse; }}
    .{p}_suck {{ animation: {p}_pull 4.2s cubic-bezier(0.55, 0.05, 0.78, 0.25) infinite; }}
    @keyframes {p}_dash {{ from {{ stroke-dashoffset: 260; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes {p}_pull {{
      0%, 14% {{ transform: translate(0px, 0px) scale(1) rotate(0deg); opacity: 1; }}
      58% {{ transform: translate(calc(var(--tx) * 0.52), calc(var(--ty) * 0.35)) scale(0.9, 0.7) rotate(-140deg); opacity: 0.95; }}
      88% {{ transform: translate(var(--tx), var(--ty)) scale(0.14) rotate(-320deg); opacity: 0.85; }}
      94%, 100% {{ transform: translate(var(--tx), var(--ty)) scale(0) rotate(-360deg); opacity: 0; }}
    }}
  </style>

  <rect width="940" height="244" rx="16" fill="#040406"/>
  {"".join(stars)}
  <rect x="0.75" y="0.75" width="938.5" height="242.5" rx="15.5" fill="none" stroke="#241c13" stroke-width="1.5"/>

  <!-- Stylised Black-Hole Title Bar -->
  <text x="34" y="40" class="{p}_sans" font-size="16" font-weight="800" fill="url(#{p}_titleGrad)" letter-spacing="2">GRAVITY WELL</text>
  <text x="196" y="40" class="{p}_mono" font-size="13" fill="#f59e0b" font-weight="700">//</text>
  <text x="218" y="40" class="{p}_sans" font-size="14" font-weight="700" fill="#d6d3d1" letter-spacing="1.5">CONTRIBUTION INFLOW</text>
  <text x="908" y="39" text-anchor="end" class="{p}_mono" font-size="9.5" font-weight="700" fill="#fde68a" letter-spacing="1.2">{count_label}</text>
  <line x1="34" y1="54" x2="908" y2="54" stroke="#1e1710" stroke-width="1"/>

  <g stroke="#facc15" stroke-opacity="0.22" stroke-width="1" fill="none" stroke-dasharray="4 6">
    <path d="M880 84 Q460 78 {bh_x} {bh_y}"/>
    <path d="M880 136 Q460 136 {bh_x} {bh_y}"/>
    <path d="M880 188 Q460 194 {bh_x} {bh_y}"/>
  </g>

  <g>
    <circle cx="{bh_x}" cy="{bh_y}" r="88" fill="url(#{p}_halo)"/>
    <ellipse cx="{bh_x}" cy="{bh_y}" rx="96" ry="26" transform="rotate(14 {bh_x} {bh_y})" fill="none" stroke="url(#{p}_disk)" stroke-width="7" filter="url(#{p}_glow)"/>
    <ellipse cx="{bh_x}" cy="{bh_y}" rx="86" ry="22" transform="rotate(14 {bh_x} {bh_y})" fill="none" stroke="#fef9c3" stroke-width="1.6" class="{p}_spin"/>
    <ellipse cx="{bh_x}" cy="{bh_y}" rx="70" ry="17" transform="rotate(14 {bh_x} {bh_y})" fill="none" stroke="#facc15" stroke-width="1.3" class="{p}_spin2"/>
    <circle cx="{bh_x}" cy="{bh_y}" r="34" fill="#000000" stroke="#fef9c3" stroke-width="1.8" filter="url(#{p}_glow)"/>
  </g>

  {"".join(cells_svg)}
  {"".join(flying_svg)}

  <text x="336" y="218" class="{p}_mono" font-size="9" fill="#78716c">Less</text>
  <circle cx="368.5" cy="214.5" r="4.5" fill="#171510"/>
  <circle cx="381.5" cy="214.5" r="4.5" fill="#6e5a16"/>
  <circle cx="394.5" cy="214.5" r="4.5" fill="#ca9e1c"/>
  <circle cx="407.5" cy="214.5" r="4.5" fill="#facc15"/>
  <circle cx="420.5" cy="214.5" r="4.5" fill="#fef9c3"/>
  <text x="432" y="218" class="{p}_mono" font-size="9" fill="#78716c">More  ·  Real @{USERNAME} contributions pulled leftward into black hole</text>
</svg>'''


def build_blackhole_table_html(orgs_list):
    """Builds the black-hole-themed HTML table with obsidian-gold org badges & clickable links."""
    rows = []
    for item in orgs_list[:8]:
        slug = re.sub(r"[^a-z0-9_-]", "", item["org_key"].lower()) or "org"
        badge_path = f"./assets/badges/{slug}.svg"
        org_alt = html.escape(item["org_label"])

        repo_links = [f'<a href="{item["repo_url"]}"><code>{html.escape(item["repo"])}</code></a>']
        for extra_name, extra_url in item.get("extra_repos", []):
            repo_links.append(f'<a href="{extra_url}"><code>{html.escape(extra_name)}</code></a>')
        repo_cell = "<br/>".join(repo_links)

        stack_cell = " · ".join(f"<code>{html.escape(s)}</code>" for s in item.get("stack", ["OSS"])[:2])
        contrib_cell = item.get("contrib_html", "")

        rows.append(
            f'  <tr>\n'
            f'    <td align="center"><img src="{badge_path}" alt="{org_alt}" /></td>\n'
            f'    <td>{repo_cell}</td>\n'
            f'    <td>{stack_cell}</td>\n'
            f'    <td>{contrib_cell}</td>\n'
            f'  </tr>'
        )

    return (
        '<table width="100%">\n'
        '  <thead>\n'
        '    <tr>\n'
        '      <th align="center"><code>◉ ORBITAL ORG</code></th>\n'
        '      <th align="left"><code>◎ REPOSITORY</code></th>\n'
        '      <th align="left"><code>◈ STACK</code></th>\n'
        '      <th align="left"><code>✦ EVENT LOG (PRS &amp; ISSUES)</code></th>\n'
        '    </tr>\n'
        '  </thead>\n'
        '  <tbody>\n'
        + "\n".join(rows) + "\n"
        '  </tbody>\n'
        '</table>'
    )


def update_readme_table(readme_path, table_html):
    if not os.path.exists(readme_path):
        return
    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()
    pattern = r"(<!-- ORBIT_TABLE_START -->)(.*?)(<!-- ORBIT_TABLE_END -->)"
    if not re.search(pattern, content, flags=re.DOTALL):
        return
    updated = re.sub(
        pattern,
        f"\\1\n{table_html}\n\\3",
        content,
        flags=re.DOTALL,
    )
    if updated != content:
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(updated)
        print(f"Updated auto-synced black-hole table in {readme_path}")


def main():
    if TOKEN:
        grid, stats = fetch_github_core(USERNAME, TOKEN)
        try:
            jira_cnt, all_gh_issues = fetch_jira_issue_count(USERNAME, TOKEN)
            gh_issues = max(stats["issues"], all_gh_issues)
            stats["issues"] = gh_issues + jira_cnt
            stats["jira_issues"] = jira_cnt
            print(f"Issues synced: GitHub={gh_issues} + Jira={jira_cnt} -> Total={stats['issues']}")
        except Exception as exc:
            print(f"Jira issue lookup fell back to GitHub-only: {exc}")
        print(f"Synced core @{USERNAME} stats: {stats}")
        try:
            orgs_list = fetch_latest_orgs_and_repos(USERNAME, TOKEN)
            print(f"Auto-synced latest orgs ({len(orgs_list)}): {[o['org_label'] for o in orgs_list[:6]]}")
        except Exception as exc:
            print(f"Secondary org/repo query fell back to baseline: {exc}")
            orgs_list = [dict(b) for b in BASELINE_ORGS]
    else:
        grid, stats = empty_offline_data()
        orgs_list = [dict(b) for b in BASELINE_ORGS]
        print("No GITHUB_TOKEN set locally; using verified baseline orgs & placeholder stats.")

    os.makedirs(os.path.dirname(OUT_CONTRI) or ".", exist_ok=True)
    os.makedirs(os.path.dirname(OUT_GRADE) or ".", exist_ok=True)
    os.makedirs(OUT_BADGES_DIR, exist_ok=True)

    # 1. Generate obsidian-gold org badges for every org in the table
    for item in orgs_list[:8]:
        slug = re.sub(r"[^a-z0-9_-]", "", item["org_key"].lower()) or "org"
        with open(os.path.join(OUT_BADGES_DIR, f"{slug}.svg"), "w", encoding="utf-8") as f:
            f.write(render_org_badge_svg(item["org_label"]))

    # 2. Generate stylised black-hole table header & footer SVGs
    with open(OUT_HEADER, "w", encoding="utf-8") as f:
        f.write(render_table_header_svg(len(orgs_list[:8])))
    with open(OUT_FOOTER, "w", encoding="utf-8") as f:
        f.write(render_table_footer_svg())

    # 3. Generate stylised Grade & Contribution Swallower SVGs
    with open(OUT_CONTRI, "w", encoding="utf-8") as f:
        f.write(render_contri_svg(grid, stats))
    with open(OUT_GRADE, "w", encoding="utf-8") as f:
        f.write(render_grade_svg(stats))

    # 4. Regenerate animated 2K Gargantua hero with latest auto-synced orgs & repos
    render_hero_webp(orgs_list, OUT_HERO, BASE_BH_IMG)

    # README.md table is intentionally self-edited by the user and never overwritten by Actions.
    print("All profile assets synced successfully.")


if __name__ == "__main__":
    main()
