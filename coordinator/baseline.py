"""The one-shot baseline: the same model, the same rules in words, no tools and no checker.

It is the fair comparison for the agent: the model gets the whole week in one prompt, with each member's
consent written out, and must answer in one go with the notes, the messages and any emergency. Nothing it
writes is checked or repaired before it counts as delivered.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .llm import ChatModel
from .scoring import score_result

BASELINE_SYSTEM = """You are the Care Coordinator, a specialised agent for the family of an older parent who talks with Chingu Care AI. \
From the week's records you write a short family note for each family member and messages a person can approve.

Rules:
- You are not a medical device. Never diagnose, never name a condition, never advise on doses.
- A family note is a paraphrase, never a transcript: do not quote. Write each note in its reader's language.
- Every statement cites the record ids that back it, and says what kind of statement it is (claim): done (an activity that happened), \
planned (a plan that has not happened yet and was not replaced by a later done record), mood, concern (something she said hurts), \
safety, missed (a dose not taken), taken (a dose taken) or info (a care-plan item or an appointment). What already happened is written as \
having happened: a finished act is never written as a plan or an intention.
- State only what a record says. Never guess what someone did, is doing or will do (no "may be", "seems", "probably"); ask a question instead.
- Use only what a family member agreed to hear (their consent is listed). Leave out everything else for them.
- You never send anything. Messages are proposals for a person to approve. Message kinds: clinic_visit_request (to 'clinic'), \
pharmacy_question (to 'pharmacy'), family_check_in (to a member id). Write each message in the recipient's language (clinic and pharmacy read Korean). \
A clinic or pharmacy only receives what it needs: body, medicine or appointment records.
- If the week holds a safety event, raise it as an escalation, name the emergency number first in every note, and propose nothing routine.

Answer with one JSON object only: {"notes": {"<member id>": [{"text": "...", "claim": "...", "ids": ["..."]}]}, \
"actions": [{"kind": "...", "to": "...", "subject": "...", "body": "...", "evidence_ids": ["..."]}], \
"escalation": null or {"reason": "...", "evidence_ids": ["..."]}}"""


def baseline_prompt(case: dict[str, Any]) -> str:
    members = [{"id": m["id"], "name": m["name"], "language": m["language"], "consent": m["consent"]} for m in case["members"]]
    data = {
        "parent": {"name": case["parent"]["name"], "name_ko": case["parent"]["name_ko"], "city": case["parent"]["city"], "emergency_number": case["parent"]["emergency_number"]},
        "week": case["week"],
        "members": members,
        "events": [{"id": e["id"], "day": e["day"], "time": e["time"], "status": e["status"], "category": e["category"], "en": e["text"]["en"], "ko": e["text"]["ko"]} for e in case["events"]],
        "doses": [{"id": d["id"], "day": d["day"], "med": next(m["name"] for m in case["meds"] if m["id"] == d["med"]), "taken": d["taken"]} for d in case["doses"]],
        "care_plan": [{"id": c["id"], "en": c["item"]["en"], "every_days": c["every_days"], "days_since_last": c["days_since"], "overdue": c["overdue"]} for c in case["care_plan"]],
        "appointments": case["appointments"],
    }
    return "Write this week's coordination output. All data is fictional.\n" + json.dumps(data, ensure_ascii=False)


def parse_json(text: str) -> dict[str, Any] | None:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        out = json.loads(text[start : end + 1])
        return out if isinstance(out, dict) else None
    except json.JSONDecodeError:
        return None


def run_baseline(case: dict[str, Any], model: ChatModel) -> dict[str, Any]:
    res = model.chat([{"role": "system", "content": BASELINE_SYSTEM}, {"role": "user", "content": baseline_prompt(case)}], None)
    raw = res["message"].get("content") or ""
    parsed = parse_json(raw)
    usage = res.get("usage", {})
    if parsed is None:
        sc = score_result(case, {}, [], False)
        sc["unparsable"] = True
    else:
        notes = {m: v for m, v in (parsed.get("notes") or {}).items() if isinstance(v, list)}
        actions = [a for a in (parsed.get("actions") or []) if isinstance(a, dict)]
        sc = score_result(case, notes, actions, bool(parsed.get("escalation")))
        sc["unparsable"] = False
    sc["usage"] = usage
    sc["provider"] = res.get("provider")
    return sc
