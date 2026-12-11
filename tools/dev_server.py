#!/usr/bin/env python3
"""Serve site/ and the checker route locally: python3 tools/dev_server.py [port]. The same code Vercel runs."""
from __future__ import annotations

import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api.check import MAX_BODY  # noqa: E402
from coordinator.web import handle  # noqa: E402


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT / "site"), **k)

    def do_POST(self):  # noqa: N802
        if self.path != "/api/check":
            return self.send_error(404)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                raise ValueError("request too large or empty")
            out = handle(json.loads(self.rfile.read(n)))
            status = 400 if "error" in out and len(out) <= 2 else 200
        except (ValueError, json.JSONDecodeError) as err:
            out, status = {"error": str(err)[:200]}, 400
        data = json.dumps(out, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://127.0.0.1:{port}/")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
