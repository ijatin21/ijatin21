import concurrent.futures
import os
import sys
from http.server import BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from scripts import generate_profile_svgs as gen  # noqa: E402


def build_live_grade_svg():
    username = os.environ.get("GH_USERNAME", "ijatin21")
    token = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    gerrit_user = os.environ.get("GERRIT_USER", "Jatinsharma")
    gerrit_email = os.environ.get("GERRIT_EMAIL", "ijatin2105@gmail.com")

    if not token:
        _, stats = gen.empty_offline_data()
        return gen.render_grade_svg(stats)

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f_core = pool.submit(gen.fetch_github_core, username, token)
        f_jira = pool.submit(gen.fetch_jira_issue_count, username, token)
        f_gerrit = pool.submit(gen.fetch_gerrit_activity, gerrit_user, gerrit_email)

        _, stats = f_core.result()

        try:
            jira_cnt, all_gh_issues = f_jira.result()
            stats["issues"] = max(stats["issues"], all_gh_issues) + jira_cnt
            stats["jira_issues"] = jira_cnt
        except Exception:
            pass

        try:
            gerrit_data = f_gerrit.result()
            stats["prs"] += gerrit_data["patches"]
            stats["commits"] += gerrit_data["merged"]
            stats["reviews"] += gerrit_data["reviews"]
            stats["total_contri"] += gerrit_data["patches"] + gerrit_data["reviews"]
        except Exception:
            pass

    return gen.render_grade_svg(stats)


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            svg = build_live_grade_svg()
            body = svg.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate, max-age=0, s-maxage=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:
            err = f"<!-- live grade error: {exc} -->".encode("utf-8")
            self.send_response(500)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(err)
