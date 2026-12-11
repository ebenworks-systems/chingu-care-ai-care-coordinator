"""Vercel function: the demo site's calls to the checker. No model, no storage, nothing sent anywhere."""

from http.server import BaseHTTPRequestHandler
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from coordinator.web import handle  # noqa: E402

MAX_BODY = 40_000


class handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: dict) -> None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:  # noqa: N802
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BODY:
                return self._send(413, {"error": "request too large or empty"})
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                return self._send(400, {"error": "a JSON object is expected"})
            result = handle(payload)
            self._send(400 if "error" in result and len(result) <= 2 else 200, result)
        except (ValueError, json.JSONDecodeError):
            self._send(400, {"error": "the request could not be read"})
        except Exception:  # noqa: BLE001
            self._send(500, {"error": "the checker failed on this request"})

    def do_GET(self) -> None:  # noqa: N802
        self._send(200, {"ok": True, "what": "POST a JSON object with op: verify_note, queue or audit"})
