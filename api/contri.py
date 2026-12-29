import concurrent.futures
import os
import sys
from http.server import BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from scripts import generate_profile_svgs as gen  # noqa: E402


def build_live_contri_svg():
    username = os.environ.get("GH_USERNAME", "ijatin21")
    token = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    gerrit_user = os.environ.get("GERRIT_USER", "Jatinsharma")
    gerrit_email = os.environ.get("GERRIT_EMAIL", "ijatin2105@gmail.com")

    if not token:
        grid, stats = gen.empty_offline_data()
        return gen.render_contri_svg(grid, stats)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_core = pool.submit(gen.fetch_github_core, username, token)
        f_gerrit = pool.submit(gen.fetch_gerrit_activity, gerrit_user, gerrit_email)

        grid, stats = f_core.result()

        try:
            gerrit_data = f_gerrit.result()
            stats["total_contri"] += gerrit_data["patches"] + gerrit_data["reviews"]
        except Exception:
            pass

    return gen.render_contri_svg(grid, stats)


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            svg = build_live_contri_svg()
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
            err = f"<!-- live contri error: {exc} -->".encode("utf-8")
            self.send_response(500)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(err)
