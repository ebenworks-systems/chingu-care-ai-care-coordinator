#!/usr/bin/env python3
"""A loopback relay for one model key.

The key for a run is handed to a command's environment and never written to a file, so a long build session
cannot reuse it from separate commands. This relay is that command: it holds the key in memory, listens only on
127.0.0.1, answers only /v1/chat/completions with the right local token, and forwards the call to the model
gateway. It prints counts, never keys, prompts or replies.

    NJERE_API_KEY=... LOCAL_TOKEN_FILE=path python3 tools/key_proxy.py --port 18555
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = os.environ.get("LLM_UPSTREAM", "")  # the chat-completions server this relay forwards to
KEY = os.environ.get("NJERE_API_KEY", "")
TOKEN = secrets.token_urlsafe(24)
COUNT = {"calls": 0, "errors": 0, "prompt": 0, "completion": 0}
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence the default access log
        pass

    def do_POST(self):
        if self.path != "/v1/chat/completions" or self.headers.get("Authorization") != f"Bearer {TOKEN}":
            self.send_response(404)
            self.end_headers()
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        req = urllib.request.Request(
            UPSTREAM + "/v1/chat/completions",
            data=body,
            headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json", "User-Agent": "care-coordinator-relay/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                data, status, headers = r.read(), r.status, r.headers
        except urllib.error.HTTPError as e:
            data, status, headers = e.read(), e.code, e.headers
        except Exception as e:  # noqa: BLE001
            data, status, headers = json.dumps({"error": type(e).__name__}).encode(), 502, {}
        with LOCK:
            COUNT["calls"] += 1
            if status != 200:
                COUNT["errors"] += 1
            else:
                try:
                    u = json.loads(data).get("usage", {})
                    COUNT["prompt"] += int(u.get("prompt_tokens", 0) or 0)
                    COUNT["completion"] += int(u.get("completion_tokens", 0) or 0)
                except Exception:  # noqa: BLE001
                    pass
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for h in ("x-njere-provider", "Retry-After"):
            if headers and headers.get(h):
                self.send_header(h, headers.get(h))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18555)
    ap.add_argument("--token-file", default=os.environ.get("LOCAL_TOKEN_FILE", ""))
    ap.add_argument("--count-file", default="")
    a = ap.parse_args()
    if not KEY:
        sys.exit("no NJERE_API_KEY in the environment")
    if a.token_file:
        fd = os.open(a.token_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(TOKEN)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"relay up on 127.0.0.1:{a.port}", flush=True)

    def report():
        while True:
            time.sleep(60)
            with LOCK:
                line = json.dumps(COUNT)
            if a.count_file:
                with open(a.count_file, "w") as f:
                    f.write(line)

    threading.Thread(target=report, daemon=True).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
