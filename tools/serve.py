#!/usr/bin/env python3
"""
Local preview server that behaves like Vercel for this site:
clean URLs (/pricing -> pricing.html), the 404 page, and a mock /api/contact.

    python tools/serve.py            # http://localhost:8080
    python tools/serve.py 3000

POST /api/contact is mocked: it prints the payload and returns success.
Set the environment variable MOCK_FAIL=1 to test the error/fallback path.
"""
import http.server
import json
import os
import sys
from pathlib import Path

PUBLIC = Path(__file__).resolve().parent.parent / "public"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(PUBLIC), **kw)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def translate_path(self, path):
        clean = path.split("?", 1)[0].split("#", 1)[0]
        p = super().translate_path(path)
        if clean != "/" and not os.path.splitext(clean)[1]:
            candidate = p.rstrip("/\\") + ".html"
            if os.path.isfile(candidate):
                return candidate
        return p

    def send_error(self, code, message=None, explain=None):
        if code == 404 and (PUBLIC / "404.html").exists():
            body = (PUBLIC / "404.html").read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().send_error(code, message, explain)

    def do_POST(self):
        if self.path.split("?")[0] != "/api/contact":
            return self.send_error(404)
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length) or b"{}")
        shown = dict(data)
        if shown.get("resumeData"):
            shown["resumeData"] = f"<{len(shown['resumeData'])} base64 chars>"
        print("\n[mock /api/contact]", json.dumps(shown, indent=2))
        fail = os.environ.get("MOCK_FAIL") == "1"
        body = json.dumps({"error": "not_configured"} if fail else {"ok": True}).encode()
        self.send_response(503 if fail else 200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f"Serving {PUBLIC} at http://localhost:{port}")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
