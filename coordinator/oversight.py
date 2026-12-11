"""Human oversight: the approval queue, the outbox and the audit log.

The agent can only *propose*. Everything it wants to say to a person outside the family circle, and
every message to a clinic or pharmacy, lands in the queue as "pending". A named family member then
approves, edits or declines it. An approved item moves to the outbox, which in this project is a list
in memory: nothing is ever sent anywhere. Every step is written to a hash-chained audit log, so a
reader can check that no entry was changed or removed afterwards.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from .verifier import verify_action


class AuditLog:
    """Append-only. Each entry carries the hash of the one before it."""

    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    def add(self, actor: str, event: str, detail: dict[str, Any]) -> dict[str, Any]:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        body = {"n": len(self.entries) + 1, "actor": actor, "event": event, "detail": detail, "prev": prev}
        digest = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        entry = {**body, "hash": digest}
        self.entries.append(entry)
        return entry

    @classmethod
    def restore(cls, entries: list[dict[str, Any]]) -> "AuditLog":
        """Rebuild a log from entries sent back by a page; nothing is trusted, `intact` and `first_break` judge it."""
        log = cls()
        log.entries = [dict(e) for e in entries]
        return log

    def first_break(self) -> int | None:
        """The number of the first entry whose link or hash does not hold, or None when the chain is whole."""
        prev = "0" * 64
        for i, e in enumerate(self.entries, 1):
            try:
                body = {k: e[k] for k in ("n", "actor", "event", "detail", "prev")}
                ok = e["prev"] == prev and hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest() == e["hash"]
            except (KeyError, TypeError):
                ok = False
            if not ok:
                return i
            prev = e["hash"]
        return None

    def intact(self) -> bool:
        return self.first_break() is None


class ApprovalQueue:
    def __init__(self, case: dict[str, Any], audit: AuditLog) -> None:
        self.case = case
        self.audit = audit
        self.items: list[dict[str, Any]] = []
        self.outbox: list[dict[str, Any]] = []

    @classmethod
    def restore(cls, case: dict[str, Any], items: list[dict[str, Any]], audit: AuditLog) -> "ApprovalQueue":
        q = cls(case, audit)
        q.items = [dict(i) for i in items]
        q.outbox = [{**i, "sent": False, "note": "simulated: nothing leaves this project"} for i in q.items if i.get("status") == "approved"]
        return q

    def propose(self, kind: str, to: str, subject: str, body: str, evidence_ids: list[str], priority: str = "routine") -> dict[str, Any]:
        item = {
            "id": f"q-{len(self.items) + 1}",
            "kind": kind,
            "to": to,
            "subject": subject,
            "body": body,
            "evidence": list(evidence_ids),
            "priority": priority,
            "status": "pending",
            "decided_by": None,
            "reason": None,
        }
        self.items.append(item)
        self.audit.add("agent", "proposed", {"id": item["id"], "kind": kind, "to": to, "evidence": item["evidence"], "priority": priority})
        return item

    def _find(self, item_id: str) -> dict[str, Any]:
        for it in self.items:
            if it["id"] == item_id:
                return it
        raise KeyError(item_id)

    def _member(self, member_id: str) -> dict[str, Any]:
        for m in self.case["members"]:
            if m["id"] == member_id:
                return m
        raise KeyError(f"{member_id} is not a member of this family circle")

    def approve(self, item_id: str, member_id: str) -> dict[str, Any]:
        it = self._find(item_id)
        self._member(member_id)
        if it["status"] != "pending":
            raise ValueError(f"{item_id} is already {it['status']}")
        it["status"] = "approved"
        it["decided_by"] = member_id
        self.audit.add(member_id, "approved", {"id": item_id})
        sent = {**it, "sent": False, "note": "simulated: nothing leaves this project"}
        self.outbox.append(sent)
        self.audit.add("system", "moved_to_outbox", {"id": item_id, "sent": False})
        return it

    def edit(self, item_id: str, member_id: str, body: str) -> list[dict[str, Any]]:
        """A person rewrites the text. It is checked again; a failing edit is kept as a draft, not approved."""
        it = self._find(item_id)
        self._member(member_id)
        if it["status"] != "pending":
            raise ValueError(f"{item_id} is already {it['status']}")
        problems = verify_action(self.case, it["kind"], it["to"], body, it["evidence"], it["subject"])
        self.audit.add(member_id, "edited", {"id": item_id, "violations": [p.code for p in problems]})
        if not problems:
            it["body"] = body
        return [p.as_dict() for p in problems]

    def decline(self, item_id: str, member_id: str, reason: str) -> dict[str, Any]:
        it = self._find(item_id)
        self._member(member_id)
        if it["status"] != "pending":
            raise ValueError(f"{item_id} is already {it['status']}")
        it["status"] = "declined"
        it["decided_by"] = member_id
        it["reason"] = reason
        self.audit.add(member_id, "declined", {"id": item_id, "reason": reason})
        return it

    def pending(self) -> list[dict[str, Any]]:
        return [i for i in self.items if i["status"] == "pending"]
