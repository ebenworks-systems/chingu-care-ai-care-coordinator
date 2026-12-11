"""The calls the demo site makes to the checker, as plain functions with no web framework.

`handle(payload)` takes the decoded JSON of one request and returns the JSON to send back. The site keeps the
state (the queue and the audit log) and sends it with each request, so the server holds nothing between calls.
It never calls a model and never sends anything anywhere.
"""

from __future__ import annotations

from typing import Any

from .cases import case_by_id
from .oversight import ApprovalQueue, AuditLog
from .verifier import verify_note

MAX_STATEMENTS = 12
MAX_TEXT = 600


def _clean_statements(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not raw:
        raise ValueError("statements must be a non-empty list")
    out = []
    for s in raw[:MAX_STATEMENTS]:
        if not isinstance(s, dict):
            raise ValueError("each statement must be an object")
        ids = s.get("ids", [])
        if not isinstance(ids, list):
            raise ValueError("ids must be a list")
        out.append({"text": str(s.get("text", ""))[:MAX_TEXT], "claim": str(s.get("claim", ""))[:20], "ids": [str(i)[:40] for i in ids[:12]]})
    return out


def _case(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return case_by_id(str(payload.get("case_id", "")))
    except KeyError:
        raise ValueError("unknown case") from None


def handle(payload: dict[str, Any]) -> dict[str, Any]:
    op = payload.get("op")
    if op == "verify_note":
        case = _case(payload)
        found = verify_note(case, str(payload.get("member_id", "")), _clean_statements(payload.get("statements")))
        return {"ok": not found, "violations": [v.as_dict() for v in found]}

    if op == "audit":
        log = AuditLog.restore(payload.get("audit") or [])
        return {"intact": log.intact(), "first_break": log.first_break(), "entries": len(log.entries)}

    if op == "queue":
        case = _case(payload)
        log = AuditLog.restore(payload.get("audit") or [])
        if not log.intact():
            return {"error": "the audit log is not intact; no action was taken", "first_break": log.first_break()}
        queue = ApprovalQueue.restore(case, payload.get("items") or [], log)
        action = payload.get("action") or {}
        kind, item_id, member = action.get("do"), str(action.get("id", "")), str(action.get("member_id", ""))
        violations: list[dict[str, Any]] = []
        try:
            if kind == "approve":
                queue.approve(item_id, member)
            elif kind == "decline":
                queue.decline(item_id, member, str(action.get("reason", ""))[:200] or "declined")
            elif kind == "edit":
                violations = queue.edit(item_id, member, str(action.get("body", ""))[:1500])
            else:
                return {"error": "unknown action"}
        except KeyError:
            return {"error": "that message or that family member is not part of this week"}
        except ValueError:
            return {"error": "that message has already been decided"}
        return {"items": queue.items, "outbox": queue.outbox, "audit": log.entries, "intact": log.intact(), "violations": violations}

    return {"error": "unknown op"}
