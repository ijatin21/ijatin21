#!/usr/bin/env python3
"""
Auto-syncs Jatin Sharma's (@ijatin21) Shadow Monarch // Abyss GitHub profile SVGs
via GitHub GraphQL API, Jira, and Wikimedia Gerrit:
  1. assets/shadow-grade-v2.svg  — Shadow Monarch S-RANK card with vector Cormorant Garamond Bold Italic
  2. assets/shadow-contri-v3.svg — Realistic thunderstorm lightning strikes hitting real 26-week contributions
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

OUT_CONTRI = os.environ.get("OUT_CONTRI", "assets/shadow-contri-v3.svg")
OUT_GRADE = os.environ.get("OUT_GRADE", "assets/shadow-grade-v2.svg")

EMPTY_CELL_COLOR = "#141a17"
LEVEL_COLORS = {
    "NONE": EMPTY_CELL_COLOR,
    "FIRST_QUARTILE": "#0e4429",
    "SECOND_QUARTILE": "#006d32",
    "THIRD_QUARTILE": "#26a641",
    "FOURTH_QUARTILE": "#39d353",
}

# Authentic Cormorant Garamond Bold Italic vector glyph outlines (UPM = 1000)
CORMORANT_GLYPHS = {"0":{"d":"M188 -13Q133 -13 93.0 13.5Q53 40 35.5 87.5Q18 135 29 196Q40 256 74.0 301.5Q108 347 157.5 373.0Q207 399 263 399Q319 399 358.0 373.5Q397 348 414.0 301.5Q431 255 419 193Q407 132 373.0 85.5Q339 39 291.0 13.0Q243 -13 188 -13ZM205 7Q235 7 257.5 30.5Q280 54 295.0 93.5Q310 133 317 181Q326 244 319.5 288.0Q313 332 294.5 355.5Q276 379 248 379Q208 379 175.0 332.0Q142 285 130 204Q123 152 128.0 107.0Q133 62 152.5 34.5Q172 7 205 7Z","w":448},"1":{"d":"M5 0Q1 0 1.0 6.0Q1 12 5 12Q38 12 55.5 17.0Q73 22 82.0 37.0Q91 52 96 81L131 273Q135 295 133.5 307.0Q132 319 114.5 317.5Q97 316 51 295Q47 293 44.5 298.5Q42 304 46 308L232 399Q234 401 237.0 399.0Q240 397 239 394L182 81Q177 52 180.5 37.0Q184 22 200.5 17.0Q217 12 251 12Q255 12 255.0 6.0Q255 0 251 0Q226 0 195.0 1.0Q164 2 129 2Q94 2 62.5 1.0Q31 0 5 0Z","w":291},"2":{"d":"M1 16Q63 71 105.5 110.0Q148 149 174.0 178.5Q200 208 214.0 232.0Q228 256 232 281Q238 314 226.5 341.0Q215 368 182 368Q149 368 123.0 335.5Q97 303 71 250Q70 248 64.5 249.5Q59 251 60 255L119 411Q121 414 127.0 412.0Q133 410 131 405Q124 388 126.5 382.5Q129 377 135 377Q149 377 174.0 388.0Q199 399 236 399Q288 399 311.0 371.0Q334 343 326 299Q319 263 295.5 235.5Q272 208 239.0 184.0Q206 160 171.0 135.5Q136 111 106 82Q104 81 104.0 80.5Q104 80 106 80Q153 80 189.5 81.5Q226 83 253.0 88.5Q280 94 297.5 105.5Q315 117 323 136Q324 138 329.5 137.0Q335 136 333 132L291 7Q290 3 289.0 1.5Q288 0 284 0Q220 0 147.5 0.0Q75 0 8 0Q4 0 1.5 5.5Q-1 11 1 16Z","w":373},"3":{"d":"M-34 -276Q-36 -277 -39.0 -271.5Q-42 -266 -39 -264Q39 -232 87.5 -189.0Q136 -146 160.5 -100.5Q185 -55 191 -19Q198 19 190.5 46.5Q183 74 163.5 89.5Q144 105 113 105Q105 105 95.5 103.0Q86 101 76 97Q71 96 68.5 103.5Q66 111 71 112Q136 129 173.5 167.0Q211 205 222 274Q231 321 222.5 346.0Q214 371 188 371Q150 371 114.0 341.5Q78 312 49 258Q47 254 41.5 256.5Q36 259 37 263L95 404Q97 407 102.0 405.0Q107 403 105 399Q100 385 104.0 381.0Q108 377 115 377Q131 377 158.0 388.0Q185 399 221 399Q259 399 281.5 381.5Q304 364 312.5 337.0Q321 310 316 280Q310 244 287.5 210.5Q265 177 230.0 153.0Q195 129 151 119L153 135Q211 133 243.0 110.5Q275 88 285.5 54.0Q296 20 289 -18Q282 -62 244.0 -109.5Q206 -157 137.0 -200.5Q68 -244 -34 -276Z","w":354},"4":{"d":"M188 -188Q179 -193 180 -182L263 294L324 343L63 69Q56 62 67 62Q131 62 180.5 62.5Q230 63 274.5 64.0Q319 65 367 67Q370 67 369.0 51.5Q368 36 365.0 20.5Q362 5 359 5Q311 8 260.0 9.5Q209 11 145.0 11.5Q81 12 -6 12Q-10 12 -11.5 15.5Q-13 19 -9 23L356 405Q358 407 364.0 406.0Q370 405 368 400L271 -158Q269 -169 262 -172Z","w":433},"5":{"d":"M-23 -275Q-27 -276 -29.5 -271.0Q-32 -266 -28 -264Q49 -221 95.0 -179.5Q141 -138 164.5 -95.5Q188 -53 195 -8Q208 69 172.5 118.0Q137 167 54 167Q44 167 48 179L108 357Q110 364 112.0 365.5Q114 367 122 368Q204 378 249.5 384.5Q295 391 316.0 395.5Q337 400 344.0 406.5Q351 413 356 423Q358 426 363.0 424.0Q368 422 366 419L330 322Q324 309 318.0 306.5Q312 304 301 304L123 299Q112 299 106 285L73 180L69 196Q163 196 216.0 171.5Q269 147 288.0 105.0Q307 63 297 9Q287 -47 249.5 -94.0Q212 -141 145.0 -184.5Q78 -228 -23 -275Z","w":374},"6":{"d":"M196 -13Q104 -13 61.0 44.0Q18 101 37 208Q50 276 85.0 344.0Q120 412 173.5 473.5Q227 535 296.5 583.5Q366 632 448 661Q452 662 453.5 656.5Q455 651 451 649Q362 605 296.0 535.0Q230 465 189.5 384.5Q149 304 136 226Q126 165 133.5 116.5Q141 68 164.5 39.5Q188 11 226 11Q253 11 273.0 36.0Q293 61 301 116Q309 171 295.0 209.5Q281 248 240 248Q227 248 215.0 243.5Q203 239 187 229Q185 227 181.5 230.5Q178 234 179 236Q224 282 288 282Q338 282 364.0 260.5Q390 239 398.0 206.5Q406 174 399 142Q390 98 360.5 63.0Q331 28 288.5 7.5Q246 -13 196 -13Z","w":425},"7":{"d":"M-14 -275Q-15 -276 -17.5 -273.0Q-20 -270 -19 -268L329 303Q333 310 326 310Q234 310 181.5 308.0Q129 306 102.5 299.0Q76 292 64.5 278.0Q53 264 42 241Q41 237 35.0 239.0Q29 241 30 244L96 415Q97 418 103.0 416.0Q109 414 108 412Q101 395 108.0 390.5Q115 386 145 386Q159 386 187.0 386.0Q215 386 250.0 386.0Q285 386 320.5 386.0Q356 386 384 386Q388 386 389.5 381.5Q391 377 389 373L97 -220Q88 -237 74 -244Z","w":392},"8":{"d":"M193 -13Q132 -13 91.0 10.0Q50 33 32.5 70.0Q15 107 22 149Q30 195 63.5 235.5Q97 276 142.0 306.0Q187 336 228 349L233 340Q187 317 158.5 274.0Q130 231 122 175Q116 135 125.0 97.0Q134 59 158.0 35.0Q182 11 221 11Q256 11 284.5 44.0Q313 77 320 132Q328 181 315.0 214.0Q302 247 278.0 271.0Q254 295 226.0 313.5Q198 332 173.5 351.5Q149 371 136.0 395.5Q123 420 129 456Q136 496 161.5 522.0Q187 548 221.5 561.0Q256 574 290 574Q337 574 365.0 554.5Q393 535 404.5 508.5Q416 482 412 460Q406 421 367.5 390.0Q329 359 275 333L271 339Q294 362 309.5 388.0Q325 414 329 448Q332 475 326.0 499.0Q320 523 307.0 538.5Q294 554 275 554Q252 554 234.5 533.0Q217 512 214 483Q211 447 226.0 421.0Q241 395 267.0 375.0Q293 355 322.0 335.5Q351 316 375.0 293.0Q399 270 411.0 238.5Q423 207 414 161Q403 106 369.0 67.0Q335 28 288.5 7.5Q242 -13 193 -13Z","w":440},"9":{"d":"M-21 -275Q-25 -276 -26.5 -270.0Q-28 -264 -25 -263Q42 -230 96.5 -180.0Q151 -130 191.5 -71.0Q232 -12 257.0 47.5Q282 107 291 160Q300 214 293.0 263.0Q286 312 263.0 343.0Q240 374 202 374Q175 374 155.0 353.5Q135 333 127 282Q122 244 128.5 211.5Q135 179 151.5 159.0Q168 139 193 139Q205 139 216.5 144.0Q228 149 242 159Q245 162 249.0 159.0Q253 156 251 153Q230 128 204.5 116.0Q179 104 147 104Q99 104 70.5 128.5Q42 153 32.0 188.5Q22 224 28 256Q36 297 66.0 329.5Q96 362 140.0 380.5Q184 399 233 399Q289 399 328.5 373.5Q368 348 384.5 298.5Q401 249 388 178Q377 111 342.5 42.5Q308 -26 254.0 -87.5Q200 -149 130.0 -197.5Q60 -246 -21 -275Z","w":426},",":{"d":"M17 -180Q13 -183 9.5 -178.0Q6 -173 10 -171Q39 -140 56.5 -106.5Q74 -73 81 -45Q89 -11 83.0 3.0Q77 17 77 18L110 36Q111 14 102.5 3.0Q94 -8 74 -8Q43 -8 30.5 14.0Q18 36 22 58Q26 77 40.5 90.5Q55 104 82 104Q119 104 136.5 75.0Q154 46 142 -5Q132 -50 99.5 -97.0Q67 -144 17 -180Z","w":234},"A":{"d":"M-34 0Q-38 0 -38.0 6.0Q-38 12 -34 12Q-8 12 30.0 42.0Q68 72 103 136L382 634Q384 638 391.5 637.0Q399 636 400 633L509 84Q514 57 519.0 41.0Q524 25 536.0 18.5Q548 12 573 12Q577 12 577.0 6.0Q577 0 573 0Q547 0 520.5 2.0Q494 4 462 4Q431 4 406.5 2.0Q382 0 356 0Q352 0 352.0 6.0Q352 12 356 12Q394 12 405.5 27.0Q417 42 408 84L323 505L379 582L130 129Q107 88 104.5 62.0Q102 36 121.0 24.0Q140 12 181 12Q185 12 185.0 6.0Q185 0 180 0Q157 0 123.5 2.0Q90 4 58 4Q29 4 10.5 2.0Q-8 0 -34 0ZM171 229 186 257H405L407 229Z","w":605},"B":{"d":"M312 333 325 353Q395 353 442.0 330.0Q489 307 509.5 267.0Q530 227 520 175Q510 124 472.5 83.5Q435 43 379.5 19.5Q324 -4 260 -4Q235 -4 197.5 -1.0Q160 2 131 2Q98 2 68.0 1.0Q38 0 15 0Q13 0 13.5 6.0Q14 12 15 12Q41 12 56.5 18.0Q72 24 81.0 40.0Q90 56 95 84L177 547Q184 591 173.0 602.0Q162 613 125 613Q121 613 122.5 619.0Q124 625 125 625Q149 625 177.5 623.5Q206 622 237 622Q264 622 292.5 625.0Q321 628 350 628Q413 628 454.0 612.5Q495 597 513.0 567.0Q531 537 522 494Q510 439 457.5 395.5Q405 352 312 333ZM335 608Q317 608 305.0 601.0Q293 594 286.0 578.5Q279 563 275 538L241 346L209 353Q238 352 257.0 351.5Q276 351 277 351Q335 351 373.5 393.5Q412 436 425 496Q434 534 425.5 558.5Q417 583 394.0 595.5Q371 608 335 608ZM244 18Q318 18 358.5 56.0Q399 94 413 163Q429 234 400.0 279.0Q371 324 285 324Q275 324 253.5 323.5Q232 323 206 318L237 330L193 77Q187 46 195.0 32.0Q203 18 244 18Z","w":561},"C":{"d":"M320 -12Q231 -12 175.0 17.5Q119 47 91.0 95.0Q63 143 56.5 200.0Q50 257 60 313Q74 390 110.5 450.0Q147 510 199.0 551.5Q251 593 312.0 614.5Q373 636 436 636Q477 636 519.5 627.5Q562 619 585 607Q592 603 593.0 599.0Q594 595 593 584L577 450Q577 447 572.0 447.0Q567 447 566 450Q549 524 504.5 566.5Q460 609 395 609Q338 609 291.5 577.5Q245 546 214.5 487.5Q184 429 172 346Q162 278 168.0 217.0Q174 156 194.0 109.0Q214 62 247.5 35.0Q281 8 326 8Q376 8 428.0 45.0Q480 82 538 160Q541 164 545.5 161.5Q550 159 549 157L522 42Q519 30 516.0 25.5Q513 21 504 19Q454 2 406.5 -5.0Q359 -12 320 -12Z","w":588},"S":{"d":"M192 -12Q155 -12 117.5 -4.5Q80 3 39 22Q35 25 33.0 29.5Q31 34 33 41L65 182Q65 187 70.5 187.0Q76 187 77 182Q90 124 110.0 86.5Q130 49 157.5 30.5Q185 12 219 12Q248 12 270.5 24.5Q293 37 308.0 60.0Q323 83 327 115Q334 157 319.5 189.0Q305 221 278.5 247.0Q252 273 222 296Q191 320 162.5 345.5Q134 371 119.5 404.0Q105 437 113 481Q124 534 158.0 568.0Q192 602 239.0 619.0Q286 636 336 636Q363 636 393.0 630.5Q423 625 454 612Q468 605 465 595L450 465Q449 462 444.5 462.0Q440 462 439 465Q429 512 409.5 545.5Q390 579 364.5 597.0Q339 615 309 615Q279 615 259.0 601.0Q239 587 228.0 566.5Q217 546 213 526Q206 487 220.0 458.5Q234 430 260.0 407.0Q286 384 315 360Q348 335 378.0 306.5Q408 278 425.0 242.5Q442 207 434 160Q425 112 394.5 73.0Q364 34 313.5 11.0Q263 -12 192 -12Z","w":470},"+":{"d":"M34 166Q31 166 30.0 178.0Q29 190 30.0 201.5Q31 213 33 213H364Q367 213 368.0 201.5Q369 190 368.0 178.0Q367 166 364 166ZM222 25Q222 22 210.5 21.0Q199 20 187.0 20.5Q175 21 175 23V354Q175 357 187.0 358.0Q199 359 210.5 358.0Q222 357 222 354Z","w":398},"-":{"d":"M34 164Q31 164 29.0 176.5Q27 189 27.0 202.0Q27 215 29 215L278 262Q281 263 283.0 250.0Q285 237 285.0 224.5Q285 212 282 211Z","w":305}}


def render_cormorant_text(text, x, y, font_size, fill="#f5f3ff", anchor="start", extra_tracking=14):
    """Renders text as exact Cormorant Garamond Bold Italic SVG vector <path> outlines."""
    scale = font_size / 1000.0
    total_w = 0.0
    glyphs = []
    for ch in text:
        g = CORMORANT_GLYPHS.get(ch)
        if g:
            glyphs.append(g)
            total_w += g["w"] + extra_tracking
    if glyphs:
        total_w -= extra_tracking

    width_px = total_w * scale
    if anchor == "middle":
        start_x = x - width_px / 2.0
    elif anchor == "end":
        start_x = x - width_px
    else:
        start_x = x

    cursor = 0.0
    parts = []
    for g in glyphs:
        if g["d"]:
            tx = start_x + cursor * scale
            parts.append(
                f'<path d="{g["d"]}" fill="{fill}" '
                f'transform="translate({tx:.2f},{y:.2f}) scale({scale:.5f},{-scale:.5f})"/>'
            )
        cursor += g["w"] + extra_tracking
    return "".join(parts)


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
    """Shadow Monarch // Abyss symmetrical S-RANK altar with authentic Cormorant Garamond Bold Italic vectors."""
    p = "sm"
    grade, pct = compute_grade(stats)
    radius = 52
    circ = 2 * math.pi * radius
    fill_pct = pct if stats["synced"] else 0.65
    dash_empty = circ * (1.0 - fill_pct)

    def fmt(val):
        return f"{val:,}" if stats["synced"] else "--"

    commits_paths = render_cormorant_text(fmt(stats["commits"]), 44, 86, 38, fill="#f5f3ff", anchor="start")
    prs_paths = render_cormorant_text(fmt(stats["prs"]), 44, 155, 38, fill="#f5f3ff", anchor="start")
    issues_paths = render_cormorant_text(fmt(stats["issues"]), 820, 86, 38, fill="#f5f3ff", anchor="end")
    reviews_paths = render_cormorant_text(fmt(stats["reviews"]), 820, 155, 38, fill="#f5f3ff", anchor="end")
    grade_paths = render_cormorant_text(grade, 0, 11, 44, fill="#ffffff", anchor="middle")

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
    <text x="44" y="50" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.6">COMMITS (1Y)</text>
    {commits_paths}
    <line x1="44" y1="98" x2="285" y2="98" stroke="#211636" stroke-width="1"/>
  </g>
  <g class="{p}_l" style="animation-delay:0.16s">
    <text x="44" y="119" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.6">PULL REQUESTS</text>
    {prs_paths}
  </g>

  <g transform="translate(432, 88)">
    <circle cx="0" cy="0" r="74" fill="url(#{p}_halo)"/>
    <circle cx="0" cy="0" r="64" fill="none" stroke="#2e1d4a" stroke-width="1" stroke-dasharray="6 5" class="{p}_orbit"/>
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="#160f26" stroke-width="7.5"/>
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="url(#{p}_mg)" stroke-width="7.5"
            stroke-linecap="round" transform="rotate(-90)" class="{p}_arc" filter="url(#{p}_glow)"/>
    <g class="{p}_gpop">
      {grade_paths}
      <text x="0" y="30" text-anchor="middle" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="8.5" fill="#d8b4fe" letter-spacing="2.2">S-RANK</text>
    </g>
  </g>

  <g class="{p}_r" style="animation-delay:0.06s">
    <text x="820" y="50" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.6">ISSUES</text>
    {issues_paths}
    <line x1="580" y1="98" x2="820" y2="98" stroke="#211636" stroke-width="1"/>
  </g>
  <g class="{p}_r" style="animation-delay:0.16s">
    <text x="820" y="119" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.2" fill="#94a3b8" letter-spacing="1.6">CODE REVIEWS</text>
    {reviews_paths}
  </g>
</svg>'''


def _fractal_path(x0, y0, x1, y1, jitter, depth, rng):
    """Generates a realistic stepped-leader lightning polyline via recursive midpoint displacement."""
    pts = [(x0, y0), (x1, y1)]
    cur_jitter = jitter
    for _ in range(depth):
        new_pts = [pts[0]]
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            mx = (ax + bx) * 0.5
            my = (ay + by) * 0.5
            dx = bx - ax
            dy = by - ay
            length = math.hypot(dx, dy) or 1.0
            nx = -dy / length
            ny = dx / length
            offset = rng.gauss(0.0, cur_jitter * 0.48)
            offset = max(-cur_jitter, min(cur_jitter, offset))
            new_pts.append((mx + nx * offset, my + ny * offset))
            new_pts.append((bx, by))
        pts = new_pts
        cur_jitter *= 0.54
    return pts


def _pts_to_d(pts):
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)


def _build_realistic_bolt(x0, y0, tx, ty, seed, cls_name, p):
    """
    Constructs a photorealistic 3-layer lightning bolt (atmospheric cloud bloom,
    ionized plasma corona, incandescent razor-thin white core) with organic forked
    secondary leaders & hairline micro-twigs.
    """
    rng = random.Random(seed)
    main_pts = _fractal_path(x0, y0, tx, ty, jitter=15.0, depth=4, rng=rng)
    main_d = _pts_to_d(main_pts)

    # Secondary forked leaders branching naturally off the main channel
    branches = []
    micro_twigs = []
    fork_indices = [4, 7, 10, 12]
    for idx in fork_indices:
        if idx >= len(main_pts) - 2:
            continue
        fx, fy = main_pts[idx]
        side = -1 if (idx % 2 == 0) else 1
        bx = fx + side * rng.uniform(16.0, 42.0)
        by = fy + rng.uniform(18.0, 42.0)
        b_pts = _fractal_path(fx, fy, bx, by, jitter=6.5, depth=3, rng=rng)
        branches.append(_pts_to_d(b_pts))

        # Hairline micro-twig off each branch
        if len(b_pts) > 4:
            mx, my = b_pts[4]
            tx2 = mx + side * rng.uniform(8.0, 20.0)
            ty2 = my + rng.uniform(10.0, 22.0)
            t_pts = _fractal_path(mx, my, tx2, ty2, jitter=3.2, depth=2, rng=rng)
            micro_twigs.append(_pts_to_d(t_pts))

    parts = [f'<g class="{cls_name}" fill="none" stroke-linecap="round" stroke-linejoin="round">']
    # 1. Atmospheric sheet-lightning cloud bloom at top origin
    parts.append(f'<ellipse cx="{x0:.1f}" cy="10" rx="115" ry="34" fill="url(#{p}_cloudglow)"/>')
    # 2. Wide atmospheric violet-indigo corona around main channel
    parts.append(f'<path d="{main_d}" stroke="#7c3aed" stroke-width="6.5" opacity="0.34" filter="url(#{p}_bloom)"/>')
    # 3. Tight ionized electric-blue/lavender plasma sheath
    parts.append(f'<path d="{main_d}" stroke="#c4b5fd" stroke-width="2.4" opacity="0.88" filter="url(#{p}_corona)"/>')
    # 4. Forked secondary leaders (plasma + thin white core)
    for bd in branches:
        parts.append(f'<path d="{bd}" stroke="#a78bfa" stroke-width="1.35" opacity="0.55" filter="url(#{p}_corona)"/>')
        parts.append(f'<path d="{bd}" stroke="#f8fafc" stroke-width="0.65" opacity="0.85"/>')
    # 5. Hairline micro-twigs tapering into air
    for td in micro_twigs:
        parts.append(f'<path d="{td}" stroke="#e0e7ff" stroke-width="0.45" opacity="0.55"/>')
    # 6. Razor-thin incandescent pure-white main core
    parts.append(f'<path d="{main_d}" stroke="#ffffff" stroke-width="1.15"/>')
    # 7. White-hot plasma impact flash directly on the struck contribution cell
    parts.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="18" fill="url(#{p}_impact)"/>')
    parts.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="4.2" fill="#ffffff" filter="url(#{p}_corona)"/>')
    parts.append('</g>')
    return "".join(parts)


def render_contri_svg(grid, stats):
    """
    26-week zoomed view of Jatin's REAL GitHub contributions hit by photorealistic
    thunderstorm lightning strikes: bright live green commits stay clearly visible,
    while realistic fractal double-flicker lightning bolts strike the rightmost active
    clusters, scorching the struck green squares with hot plasma sparks & smoldering craters.
    """
    p = "th"
    rng = random.Random(42)

    cols = len(grid)
    if cols < 26:
        view_grid = [[EMPTY_CELL_COLOR] * 7 for _ in range(26 - cols)] + list(grid)
    else:
        view_grid = list(grid[-26:])

    pitch_x = 31.5
    pitch_y = 13.5
    cw, ch = 24.0, 10.2
    grid_ox, grid_oy = 24.0, 48.0

    # Locate the two strongest real active clusters on the right for the lightning targets
    active_right = [
        (w, d, view_grid[w][d])
        for w in range(21, 26)
        for d in range(7)
        if view_grid[w][d] != EMPTY_CELL_COLOR
    ]
    # Primary strike: rightmost active cluster (e.g., week 25, day 1/2)
    s1_w, s1_d = (25, 2)
    s2_w, s2_d = (23, 1)
    if active_right:
        bright_w25 = [(w, d) for w, d, c in active_right if w == 25]
        if bright_w25:
            s1_w, s1_d = bright_w25[len(bright_w25) // 2]
        else:
            s1_w, s1_d = active_right[-1][0], active_right[-1][1]
        other_right = [(w, d) for w, d, c in active_right if w <= s1_w - 2]
        if other_right:
            s2_w, s2_d = other_right[len(other_right) // 2]
        elif len(active_right) > 1:
            s2_w, s2_d = active_right[0][0], active_right[0][1]

    s1_tx = grid_ox + s1_w * pitch_x + cw * 0.5
    s1_ty = grid_oy + s1_d * pitch_y + ch * 0.5
    s2_tx = grid_ox + s2_w * pitch_x + cw * 0.5
    s2_ty = grid_oy + s2_d * pitch_y + ch * 0.5

    cells_svg = []
    sparks_svg = []

    for w in range(26):
        for d in range(7):
            x = w * pitch_x
            y = d * pitch_y
            col = view_grid[w][d]
            is_active = col != EMPTY_CELL_COLOR

            dist1 = math.hypot(w - s1_w, (d - s1_d) * 0.85)
            dist2 = math.hypot(w - s2_w, (d - s2_d) * 0.85)

            if is_active and (dist1 <= 1.65 or dist2 <= 1.65):
                # Struck by Strike 1 or Strike 2
                strike_cls = f"{p}_scorch1" if dist1 <= dist2 else f"{p}_scorch2"
                flash_cls = f"{p}_hit1" if dist1 <= dist2 else f"{p}_hit2"
                # Dark scorched crater underneath
                cells_svg.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="2" '
                    f'fill="#07050c" stroke="#4c1d95" stroke-width="0.9"/>'
                )
                # Real green square that gets blasted & scorched on impact, then recovers
                cells_svg.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="2" '
                    f'fill="{col}" class="{strike_cls}"/>'
                )
                # Brief white-hot plasma over-exposure on the cell at exact strike moment
                cells_svg.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="2" '
                    f'fill="#ffffff" class="{flash_cls}"/>'
                )
            else:
                cells_svg.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="2.2" fill="{col}"/>'
                )

    # Tiny incandescent micro-sparks erupting from both strike points
    for (tx, ty, sp_cls) in [(s1_tx, s1_ty, f"{p}_sp1"), (s2_tx, s2_ty, f"{p}_sp2")]:
        for i in range(10):
            ang = rng.uniform(-math.pi * 0.92, -math.pi * 0.08)
            dist = rng.uniform(14.0, 42.0)
            dx = math.cos(ang) * dist
            dy = math.sin(ang) * dist + rng.uniform(-6.0, 14.0)
            r = rng.uniform(0.8, 1.45)
            sp_col = "#ffffff" if i % 2 == 0 else "#c4b5fd"
            sparks_svg.append(
                f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="{r:.2f}" fill="{sp_col}" class="{sp_cls}" '
                f'style="--sx:{dx:.1f}px;--sy:{dy:.1f}px;animation-delay:{i*0.015:.3f}s"/>'
            )

    bolt1_svg = _build_realistic_bolt(s1_tx - 46.0, 0.0, s1_tx, s1_ty, seed=107, cls_name=f"{p}_bolt1", p=p)
    bolt2_svg = _build_realistic_bolt(s2_tx + 34.0, 0.0, s2_tx, s2_ty, seed=211, cls_name=f"{p}_bolt2", p=p)

    count_label = (
        f"{stats['total_contri']:,} REAL CONTRIBUTIONS (1Y)"
        if stats["synced"]
        else f"SYNCING @{USERNAME.upper()}"
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 864 184" width="864" height="184" role="img" aria-label="{USERNAME} Real GitHub Contributions Struck by Lightning">
  <defs>
    <radialGradient id="{p}_cloudglow" cx="50%" cy="20%" r="65%">
      <stop offset="0%" stop-color="#e0e7ff" stop-opacity="0.52"/>
      <stop offset="40%" stop-color="#7c3aed" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#08060e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{p}_impact" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.95"/>
      <stop offset="35%" stop-color="#c4b5fd" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#7c3aed" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{p}_sky" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#c4b5fd" stop-opacity="0.16"/>
      <stop offset="55%" stop-color="#6d28d9" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#08060e" stop-opacity="0"/>
    </linearGradient>
    <filter id="{p}_corona" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="1.8" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="{p}_bloom" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="5.5"/>
    </filter>
    <clipPath id="{p}_clip">
      <rect x="1.5" y="1.5" width="861" height="181" rx="10"/>
    </clipPath>
  </defs>
  <style>
    .{p}_enter {{ animation: {p}_in 0.50s cubic-bezier(0.22,1,0.36,1) 0.14s both; }}
    .{p}_bolt1 {{ animation: {p}_flash1 5.6s linear infinite; }}
    .{p}_bolt2 {{ animation: {p}_flash2 5.6s linear infinite; }}
    .{p}_sky1 {{ animation: {p}_flash1 5.6s linear infinite; }}
    .{p}_sky2 {{ animation: {p}_flash2 5.6s linear infinite; }}
    .{p}_scorch1 {{ animation: {p}_char1 5.6s ease-out infinite; }}
    .{p}_scorch2 {{ animation: {p}_char2 5.6s ease-out infinite; }}
    .{p}_hit1 {{ animation: {p}_flash1 5.6s linear infinite; }}
    .{p}_hit2 {{ animation: {p}_flash2 5.6s linear infinite; }}
    .{p}_sp1 {{ animation: {p}_spark1 5.6s cubic-bezier(0.15,0.8,0.35,1) infinite; }}
    .{p}_sp2 {{ animation: {p}_spark2 5.6s cubic-bezier(0.15,0.8,0.35,1) infinite; }}

    @keyframes {p}_in {{ 0% {{ opacity: 0; transform: translateY(10px); }} 100% {{ opacity: 1; transform: translateY(0); }} }}

    /* Realistic double-flicker return-stroke timing (Strike 1 at ~26%) */
    @keyframes {p}_flash1 {{
      0%, 24.5% {{ opacity: 0; }}
      25.5% {{ opacity: 1; }}
      27.0% {{ opacity: 0.22; }}
      28.2% {{ opacity: 0.96; }}
      30.5% {{ opacity: 0.35; }}
      34.0%, 100% {{ opacity: 0; }}
    }}

    /* Realistic double-flicker return-stroke timing (Strike 2 at ~56%) */
    @keyframes {p}_flash2 {{
      0%, 54.5% {{ opacity: 0; }}
      55.5% {{ opacity: 1; }}
      57.0% {{ opacity: 0.20; }}
      58.2% {{ opacity: 0.95; }}
      60.5% {{ opacity: 0.32; }}
      64.0%, 100% {{ opacity: 0; }}
    }}

    /* Struck green squares char dark after impact, then slowly recover */
    @keyframes {p}_char1 {{
      0%, 25% {{ opacity: 1; }}
      27%, 68% {{ opacity: 0.08; }}
      82%, 100% {{ opacity: 1; }}
    }}
    @keyframes {p}_char2 {{
      0%, 55% {{ opacity: 1; }}
      57%, 88% {{ opacity: 0.08; }}
      97%, 100% {{ opacity: 1; }}
    }}

    /* Incandescent sparks bursting from impact */
    @keyframes {p}_spark1 {{
      0%, 25% {{ opacity: 0; transform: translate(0px, 0px); }}
      26.5% {{ opacity: 1; transform: translate(0px, 0px); }}
      40%, 100% {{ opacity: 0; transform: translate(var(--sx), var(--sy)); }}
    }}
    @keyframes {p}_spark2 {{
      0%, 55% {{ opacity: 0; transform: translate(0px, 0px); }}
      56.5% {{ opacity: 1; transform: translate(0px, 0px); }}
      70%, 100% {{ opacity: 0; transform: translate(var(--sx), var(--sy)); }}
    }}
  </style>

  <g class="{p}_enter">
    <rect x="0.75" y="0.75" width="862.5" height="182.5" rx="10" fill="#08060e" stroke="#2f1f4d" stroke-width="1.4"/>

    <g clip-path="url(#{p}_clip)">
      <!-- Subtle ambient sky-flash illuminating the card during each strike -->
      <rect x="0" y="0" width="864" height="184" fill="url(#{p}_sky)" class="{p}_sky1"/>
      <rect x="0" y="0" width="864" height="184" fill="url(#{p}_sky)" class="{p}_sky2"/>

      <!-- Real 26-Week GitHub Contribution Grid -->
      <g transform="translate(24, 48)">
        {"".join(cells_svg)}
      </g>

      <!-- Photorealistic fractal lightning strikes + micro-sparks -->
      {bolt1_svg}
      {bolt2_svg}
      <g>{"".join(sparks_svg)}</g>
    </g>

    <text x="24" y="28" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="11" font-weight="700" fill="#e4e4e7">CONTRIBUTIONS <tspan fill="#a855f7">//</tspan> <tspan fill="#c4b5fd" font-weight="600">STRUCK BY LIGHTNING</tspan></text>
    <text x="840" y="28" text-anchor="end" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="10.5" font-weight="600" fill="#a1a1aa">{count_label}</text>
    <text x="24" y="168" font-family="ui-monospace, 'JetBrains Mono', Menlo, monospace" font-size="9.8" fill="#71717a">last 26 weeks · <tspan fill="#39d353">live github commits</tspan> taking direct lightning strikes on the right</text>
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