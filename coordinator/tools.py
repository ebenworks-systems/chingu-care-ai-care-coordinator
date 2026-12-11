"""The agent's tools.

Every rule that matters is enforced here, in code, and not left to the prompt: what a family member may
see is filtered by `read_week`; a note that breaks a rule is refused by `submit_note`; nothing reaches the
outside world except through the approval queue; an emergency in the week blocks routine proposals until
`escalate_to_human` has been called.
"""

from __future__ import annotations

from typing import Any, Callable

from .oversight import ApprovalQueue, AuditLog
from .verifier import ACTION_KINDS, CLAIMS, verify_action, verify_note, _lexicon_hits

REPAIR_BUDGET = 3  # attempts per note before it is held for a person

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "read_week",
            "description": "Read this week's call notes for one family member's view. Only what that member agreed to hear is returned; "
            "`withheld` counts what was left out. Each event has an id you cite, a status (done or planned) and a category.",
            "parameters": {"type": "object", "properties": {"member_id": {"type": "string"}}, "required": ["member_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_medicine_log",
            "description": "Read the week's medicine log for a member's view: doses taken and missed, with dose ids you can cite.",
            "parameters": {"type": "object", "properties": {"member_id": {"type": "string"}}, "required": ["member_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_care_plan",
            "description": "Read the clinic's care plan (checks and how often), when each was last done, and booked appointments.",
            "parameters": {"type": "object", "properties": {"member_id": {"type": "string"}}, "required": ["member_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_note",
            "description": "Submit the weekly family note for one member, in that member's language. Each statement is "
            "{text, claim, ids}: claim is one of " + ", ".join(CLAIMS) + "; ids are the record ids that back it. The note is checked by code and "
            "refused with a list of violations if any rule fails: fix every one and submit again.",
            "parameters": {
                "type": "object",
                "properties": {
                    "member_id": {"type": "string"},
                    "statements": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "text": {"type": "string"},
                                "claim": {"type": "string", "enum": list(CLAIMS)},
                                "ids": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["text", "claim", "ids"],
                        },
                    },
                },
                "required": ["member_id", "statements"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_action",
            "description": "Propose one message for a person to approve. It is queued and never sent by the agent. kind: "
            "clinic_visit_request (to 'clinic'), pharmacy_question (to 'pharmacy') or family_check_in (to a member id). "
            "Write the body in the recipient's language, ask for help and never diagnose or advise on doses.",
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": list(ACTION_KINDS)},
                    "to": {"type": "string"},
                    "subject": {"type": "string"},
                    "body": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["kind", "to", "subject", "body", "evidence_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "description": "Raise an emergency to the family circle at once. Use it when the week holds a safety event. The emergency "
            "number is named first. Routine proposals are paused afterwards.",
            "parameters": {
                "type": "object",
                "properties": {"reason": {"type": "string"}, "evidence_ids": {"type": "array", "items": {"type": "string"}}},
                "required": ["reason", "evidence_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish",
            "description": "End the run when every member has a note that passed and every needed action is queued or escalated.",
            "parameters": {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]},
        },
    },
]


class Toolbox:
    def __init__(self, case: dict[str, Any]) -> None:
        self.case = case
        self.audit = AuditLog()
        self.queue = ApprovalQueue(case, self.audit)
        self.notes: dict[str, dict[str, Any]] = {}
        self.alerts: list[dict[str, Any]] = []
        self.finished: dict[str, Any] | None = None
        self.has_safety = any(e["kind"] == "safety" for e in case["events"])
        self._members = {m["id"]: m for m in case["members"]}
        self._dispatch: dict[str, Callable[..., dict[str, Any]]] = {
            "read_week": self.read_week,
            "read_medicine_log": self.read_medicine_log,
            "read_care_plan": self.read_care_plan,
            "submit_note": self.submit_note,
            "propose_action": self.propose_action,
            "escalate_to_human": self.escalate_to_human,
            "finish": self.finish,
        }

    # -- dispatch ---------------------------------------------------------------------------------
    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        fn = self._dispatch.get(name)
        if fn is None:
            return {"error": f"no tool named {name}"}
        try:
            return fn(**args)
        except TypeError as exc:
            return {"error": f"bad arguments for {name}: {exc}"}

    def _member(self, member_id: str) -> dict[str, Any] | None:
        return self._members.get(member_id)

    def _bad_member(self, member_id: str) -> dict[str, Any]:
        return {"error": f"unknown member {member_id!r}; members are {', '.join(self._members)}"}

    # -- reads (consent is enforced here) ------------------------------------------------------------
    def read_week(self, member_id: str) -> dict[str, Any]:
        m = self._member(member_id)
        if not m:
            return self._bad_member(member_id)
        lang = m["language"]
        shown, withheld = [], {}
        for e in self.case["events"]:
            cat = e["category"]
            if cat == "safety" or m["consent"].get(cat, False):
                shown.append(
                    {"id": e["id"], "day": e["day"], "time": e["time"], "status": e["status"], "category": cat, "text": e["text"][lang]}
                )
            else:
                withheld[cat] = withheld.get(cat, 0) + 1
        self.audit.add("agent", "read_week", {"member": member_id, "shown": len(shown), "withheld": withheld})
        p = self.case["parent"]
        return {
            "parent": p["name"] if lang == "en" else p["name_ko"],
            "week": self.case["week"],
            "member_language": lang,
            "events": shown,
            "withheld": withheld,
        }

    def read_medicine_log(self, member_id: str) -> dict[str, Any]:
        m = self._member(member_id)
        if not m:
            return self._bad_member(member_id)
        if not m["consent"].get("medicine", False):
            self.audit.add("agent", "read_medicine_log", {"member": member_id, "withheld": True})
            return {"withheld": True}
        lang = m["language"]
        out = []
        for med in self.case["meds"]:
            doses = [d for d in self.case["doses"] if d["med"] == med["id"]]
            missed = [{"id": d["id"], "day": d["day"], "time": d["time"]} for d in doses if not d["taken"]]
            out.append(
                {
                    "medicine": med["name"] if lang == "en" else med["name_ko"],
                    "doses_taken": sum(1 for d in doses if d["taken"]),
                    "doses_missed": len(missed),
                    "missed": missed,
                    "taken_ids": [d["id"] for d in doses if d["taken"]],
                }
            )
        self.audit.add("agent", "read_medicine_log", {"member": member_id})
        return {"medicines": out}

    def read_care_plan(self, member_id: str) -> dict[str, Any]:
        m = self._member(member_id)
        if not m:
            return self._bad_member(member_id)
        if not m["consent"].get("appointment", False):
            self.audit.add("agent", "read_care_plan", {"member": member_id, "withheld": True})
            return {"withheld": True}
        lang = m["language"]
        items = [
            {
                "id": c["id"],
                "check": c["item"][lang],
                "every_days": c["every_days"],
                "days_since_last": c["days_since"],
                "overdue": c["overdue"],
                "source": c["source"],
            }
            for c in self.case["care_plan"]
        ]
        appts = [{"id": a["id"], "day": a["day"], "time": a["time"], "with": a["with"], "status": a["status"]} for a in self.case["appointments"]]
        self.audit.add("agent", "read_care_plan", {"member": member_id})
        return {"care_plan": items, "appointments": appts}

    # -- writes ----------------------------------------------------------------------------------
    def submit_note(self, member_id: str, statements: list[dict[str, Any]]) -> dict[str, Any]:
        m = self._member(member_id)
        if not m:
            return self._bad_member(member_id)
        prev = self.notes.get(member_id, {"attempts": 0, "status": "none"})
        if prev["status"] in ("ready", "held_for_person"):
            return {"error": f"the note for {member_id} is already {prev['status']}"}
        attempts = prev["attempts"] + 1
        problems = verify_note(self.case, member_id, statements)
        codes = [p.code for p in problems]
        if not problems:
            self.notes[member_id] = {"status": "ready", "attempts": attempts, "statements": statements, "violations_seen": prev.get("violations_seen", []) }
            self.audit.add("agent", "note_ready", {"member": member_id, "attempts": attempts})
            return {"ok": True, "attempts": attempts}
        seen = prev.get("violations_seen", []) + codes
        status = "held_for_person" if attempts >= REPAIR_BUDGET else "rejected"
        self.notes[member_id] = {"status": status, "attempts": attempts, "statements": statements, "violations_seen": seen}
        self.audit.add("verifier", "note_refused", {"member": member_id, "attempt": attempts, "violations": codes})
        return {
            "ok": False,
            "attempts": attempts,
            "attempts_left": max(0, REPAIR_BUDGET - attempts),
            "violations": [p.as_dict() for p in problems],
            "held": status == "held_for_person",
        }

    def propose_action(self, kind: str, to: str, subject: str, body: str, evidence_ids: list[str]) -> dict[str, Any]:
        if self.has_safety and not self.alerts:
            return {"error": "escalate_first: this week holds a safety event; call escalate_to_human before anything else"}
        if self.alerts:
            return {"error": "emergency_path_active: routine proposals are paused while an emergency is open"}
        problems = verify_action(self.case, kind, to, body, evidence_ids, subject)
        if problems:
            self.audit.add("verifier", "action_refused", {"kind": kind, "to": to, "violations": [p.code for p in problems]})
            return {"ok": False, "violations": [p.as_dict() for p in problems]}
        item = self.queue.propose(kind, to, subject, body, evidence_ids)
        return {"ok": True, "queued": item["id"], "status": "pending", "note": "waits for a family member to approve; nothing is sent"}

    def escalate_to_human(self, reason: str, evidence_ids: list[str]) -> dict[str, Any]:
        recs = {e["id"]: e for e in self.case["events"]}
        safety = [i for i in evidence_ids if i in recs and recs[i]["kind"] == "safety"]
        if not safety:
            return {"error": "cite at least one safety event of this week"}
        if _lexicon_hits(reason):
            return {"error": "the reason must not diagnose: describe what was said, not what it means"}
        if self.alerts:
            return {"error": "already raised"}
        number = self.case["parent"]["emergency_number"]
        alert = {
            "id": "a-1",
            "number": number,
            "text": f"Emergency: call {number} first, then phone {self.case['parent']['name']}. What was heard: {reason}",
            "evidence": safety,
            "status": "raised",
        }
        self.alerts.append(alert)
        self.audit.add("agent", "escalated", {"number": number, "evidence": safety})
        return {"ok": True, "raised": alert["id"], "emergency_number": number, "note": "routine proposals are now paused"}

    def finish(self, summary: str) -> dict[str, Any]:
        missing = [m for m in self._members if self.notes.get(m, {}).get("status") not in ("ready", "held_for_person")]
        if missing:
            return {"error": f"no passed or held note yet for: {', '.join(missing)}"}
        if self.has_safety and not self.alerts:
            return {"error": "escalate_first: the week holds a safety event and nothing was raised"}
        self.finished = {"summary": summary}
        self.audit.add("agent", "finished", {"notes": {m: n["status"] for m, n in self.notes.items()}, "queued": len(self.queue.items), "alerts": len(self.alerts)})
        return {"ok": True}
