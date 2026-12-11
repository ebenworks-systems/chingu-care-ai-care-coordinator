"""The model client.

`HttpModel` speaks the OpenAI chat-completions shape with tool calls, so it works with any compatible
endpoint. In the recordings of this project the endpoint was Njere Engine, Ebenworks' own model
gateway, and the provider that answered each call is read from the `x-njere-provider` response header
and kept with the call. The base address and key come from the environment, never from the code.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Protocol


class ChatModel(Protocol):
    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Return {"message": assistant message, "usage": {...}, "provider": str | None, "latency_s": float}."""


class ModelError(RuntimeError):
    pass


class HttpModel:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 2500,
        timeout: float = 180.0,
        retries: int = 3,
    ) -> None:
        base = (base_url or os.environ.get("LLM_BASE_URL") or "").rstrip("/")
        if not base:
            raise ModelError("no model endpoint: set LLM_BASE_URL to an OpenAI-compatible chat-completions server")
        self.url = base + "/chat/completions" if base.endswith("/v1") else base + "/v1/chat/completions"
        self.api_key = api_key or os.environ.get("LLM_API_KEY") or os.environ.get("NJERE_API_KEY") or ""
        self.model = model or os.environ.get("LLM_MODEL") or "sonnet"
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.retries = retries
        if not self.api_key:
            raise ModelError("no model key: set LLM_API_KEY (or NJERE_API_KEY) in the environment")

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": self.temperature, "max_tokens": self.max_tokens}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        data = json.dumps(body).encode()
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(
                self.url,
                data=data,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json", "User-Agent": "care-coordinator/1.0"},
            )
            t0 = time.time()
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    payload = json.loads(resp.read())
                    provider = resp.headers.get("x-njere-provider")
                msg = payload["choices"][0]["message"]
                return {
                    "message": {k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")},
                    "usage": payload.get("usage", {}),
                    "provider": provider,
                    "latency_s": round(time.time() - t0, 2),
                }
            except urllib.error.HTTPError as exc:
                last = exc
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                if exc.code in (429, 500, 502, 503, 504) and attempt < self.retries:
                    time.sleep(min(float(retry_after) if retry_after and retry_after.isdigit() else 2 ** (attempt + 1), 30))
                    continue
                raise ModelError(f"model call failed: HTTP {exc.code}") from exc
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
                last = exc
                if attempt < self.retries:
                    time.sleep(2 ** (attempt + 1))
                    continue
                raise ModelError(f"model call failed: {type(exc).__name__}") from exc
        raise ModelError(f"model call failed: {last}")
