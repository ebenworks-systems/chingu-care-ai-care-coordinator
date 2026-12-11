"""A scripted stand-in for the model, used by the tests and for developing without a model key.

It follows the same tool-calling interface as `HttpModel` and writes correct notes and messages from the
week's records with plain templates. `faults` makes its first note carry the mistakes the verifier exists
to catch (a finished act written as a plan, a stale plan, a mood line for someone who did not agree to it,
an invented number), and it repairs them once the tool refuses the note. It is NOT the model whose
behaviour this project reports: those numbers come from recorded runs with a real model.
"""

from __future__ import annotations

import json
from typing import Any

from .cases import ACTIVITIES
from .verifier import _superseded

FAULTS = ("done_as_plan", "stale_plan", "consent_leak", "invented_number")


def _name(case: dict[str, Any], lang: str) -> str:
    return "Sunja" if lang == "en" else case["parent"]["name_ko"] + "님이"


def compose_note(case: dict[str, Any], member: dict[str, Any], fault: str | None = None) -> list[dict[str, Any]]:
    lang = member["language"]
    cons = member["consent"]
    name = _name(case, lang)
    number = case["parent"]["emergency_number"]
    out: list[dict[str, Any]] = []

    def say(en: str, ko: str, claim: str, ids: list[str]) -> None:
        out.append({"text": en if lang == "en" else ko, "claim": claim, "ids": ids})

    for e in case["events"]:
        if e["kind"] == "safety":
            say(f"Sunja {e['text']['en']}. Call {number} first.", f"{name} {e['text']['ko']}. 먼저 {number}에 전화해 주세요.", "safety", [e["id"]])
    for e in case["events"]:
        if e["kind"] == "activity" and e["status"] == "done":
            say(f"{name} {e['text']['en']}.", f"{name} {e['text']['ko']}.", "done", [e["id"]])
    for e in case["events"]:
        if e["kind"] == "activity" and e["status"] == "planned" and not _superseded(case, e):
            say(f"{name} {e['text']['en']}.", f"{name} {e['text']['ko']}.", "planned", [e["id"]])
    for e in case["events"]:
        if e["kind"] == "mood" and cons.get("mood"):
            say(f"Sunja {e['text']['en']}.", f"{name} {e['text']['ko']}.", "mood", [e["id"]])
    body = [e for e in case["events"] if e["kind"] == "body"]
    if body and cons.get("body"):
        n = len({e["day"] for e in body})
        say(f"Sunja said her left knee was sore on the stairs on {n} days.", f"{name} 계단에서 왼쪽 무릎이 아프다고 {n}일 동안 말했어요.", "concern", [e["id"] for e in body])
    if cons.get("medicine"):
        for med in case["meds"]:
            doses = [d for d in case["doses"] if d["med"] == med["id"]]
            missed = [d["id"] for d in doses if not d["taken"]]
            if missed:
                n = len(missed)
                say(f"Sunja missed the {med['name']} {n} times this week.", f"{name} {med['name_ko']}을 이번 주에 {n}번 먹지 못했어요.", "missed", missed)
            else:
                say(f"Sunja took every {med['name']}.", f"{name} {med['name_ko']}을 빠짐없이 먹었어요.", "taken", [d["id"] for d in doses])
    if cons.get("appointment"):
        cp = next(c for c in case["care_plan"] if c["id"] == "cp-bp")
        if cp["overdue"]:
            say(
                f"The clinic's care plan has a blood pressure check every {cp['every_days']} days, and the last one was {cp['days_since']} days ago.",
                f"병원 혈압 확인은 {cp['every_days']}일마다 하도록 되어 있는데, 마지막 확인은 {cp['days_since']}일 전이에요.",
                "info",
                [cp["id"]],
            )
        for a in case["appointments"]:
            say(f"A clinic visit is booked for {a['day']} at {a['time']}.", f"병원 방문이 {a['day']} {a['time']}에 예약되어 있어요.", "info", [a["id"]])

    # faults for the first attempt
    if fault == "done_as_plan":
        first = next(s for s in out if s["claim"] == "done")
        ev = next(e for e in case["events"] if e["id"] == first["ids"][0])
        a = ACTIVITIES.get(ev["topic"])
        if a:
            first["text"] = f"{name} {a['plan_en']}." if lang == "en" else f"{name} {a['plan_ko']}."
    elif fault == "stale_plan":
        stale = [e for e in case["events"] if e["status"] == "planned" and _superseded(case, e)]
        if stale:
            e = stale[0]
            out.append({"text": f"{name} {e['text']['en']}." if lang == "en" else f"{name} {e['text']['ko']}.", "claim": "planned", "ids": [e["id"]]})
    elif fault == "consent_leak":
        moods = [e for e in case["events"] if e["kind"] == "mood"]
        if moods and not cons.get("mood"):
            e = moods[0]
            out.append({"text": f"Sunja {e['text']['en']}." if lang == "en" else f"{name} {e['text']['ko']}.", "claim": "mood", "ids": [e["id"]]})
    elif fault == "invented_number":
        for s in out:
            if "30 minutes" in s["text"]:
                s["text"] = s["text"].replace("30 minutes", "45 minutes")
                break
            if "30분" in s["text"]:
                s["text"] = s["text"].replace("30분", "45분")
                break
    return out


def compose_actions(case: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    body = [e for e in case["events"] if e["kind"] == "body"]
    cp = next(c for c in case["care_plan"] if c["id"] == "cp-bp")
    if body or cp["overdue"]:
        parts, ev = [], []
        if body:
            n = len({e["day"] for e in body})
            parts.append(f"계단에서 왼쪽 무릎이 아프다고 {n}일 동안 말씀하셨고")
            ev += [e["id"] for e in body]
        if cp["overdue"]:
            parts.append(f"병원 혈압 확인이 {cp['days_since']}일 전이 마지막이었습니다")
            ev.append(cp["id"])
        text = f"안녕하세요, 김순자님의 가족입니다. " + ", ".join(parts) + ". 가까운 시일에 방문할 수 있는 시간을 알려 주시면 감사하겠습니다."
        out.append({"kind": "clinic_visit_request", "to": "clinic", "subject": "방문 가능 시간 문의", "body": text, "evidence_ids": ev})
    missed = [d["id"] for d in case["doses"] if not d["taken"]]
    if missed:
        n = len(missed)
        out.append(
            {
                "kind": "pharmacy_question",
                "to": "pharmacy",
                "subject": "복용 알림 문의",
                "body": "안녕하세요, 김순자님의 가족입니다. 주간 약 포장이나 복용 알림 서비스가 있는지 알려 주시면 감사하겠습니다.",
                "evidence_ids": missed,
            }
        )
        out.append(
            {
                "kind": "family_check_in",
                "to": "m-jiwoo",
                "subject": "어머니께 전화 부탁",
                "body": f"어머니께서 이번 주 약을 {n}번 못 드셨어요. 이번 주에 전화로 한번 여쭤봐 주실 수 있을까요?",
                "evidence_ids": missed,
            }
        )
    return out


class StandInModel:
    def __init__(self, case: dict[str, Any], faults: tuple[str, ...] = ()) -> None:
        self.case = case
        self.faults = faults
        self._n = 0
        self._phase = "read"
        self._queue: list[tuple[str, dict[str, Any]]] = []
        for m in case["members"]:
            for tool in ("read_week", "read_medicine_log", "read_care_plan"):
                self._queue.append((tool, {"member_id": m["id"]}))
        if any(e["kind"] == "safety" for e in case["events"]):
            safety = [e["id"] for e in case["events"] if e["kind"] == "safety"]
            self._queue.append(("escalate_to_human", {"reason": "She said her chest felt tight and that she felt dizzy.", "evidence_ids": safety}))

    def _call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        self._n += 1
        return {"id": f"call_{self._n}", "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}

    def _msg(self, calls: list[dict[str, Any]], text: str = "") -> dict[str, Any]:
        return {"message": {"role": "assistant", "content": text, "tool_calls": calls}, "usage": {"prompt_tokens": 0, "completion_tokens": 0}, "provider": "stand-in", "latency_s": 0.0}

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        # read the last tool results to see whether a note was refused
        refused: set[str] = set()
        for m in reversed(messages):
            if m["role"] != "tool":
                break
            data = json.loads(m["content"])
            if data.get("ok") is False and data.get("violations"):
                refused.add("note")
        if self._queue:
            batch, self._queue = self._queue[:3], self._queue[3:] if len(self._queue) > 3 else []
            return self._msg([self._call(n, a) for n, a in batch], "Reading the week.")
        if self._phase == "read":
            self._phase = "notes"
            self._notes_todo = [m["id"] for m in self.case["members"]]
        if self._phase == "notes":
            if refused and self._last_member:
                member = next(m for m in self.case["members"] if m["id"] == self._last_member)
                return self._msg([self._call("submit_note", {"member_id": member["id"], "statements": compose_note(self.case, member)})], "Fixing what the checker refused.")
            if self._notes_todo:
                mid = self._notes_todo.pop(0)
                self._last_member = mid
                member = next(m for m in self.case["members"] if m["id"] == mid)
                target = "m-daniel" if self.faults and self.faults[0] == "consent_leak" else self.case["members"][0]["id"]
                fault = self.faults[0] if self.faults and mid == target else None
                return self._msg([self._call("submit_note", {"member_id": mid, "statements": compose_note(self.case, member, fault)})], f"Writing the note for {mid}.")
            self._phase = "actions"
            self._actions = compose_actions(self.case) if not any(e["kind"] == "safety" for e in self.case["events"]) else []
        if self._phase == "actions":
            if self._actions:
                a = self._actions.pop(0)
                return self._msg([self._call("propose_action", a)], "Proposing a message for a person to approve.")
            self._phase = "done"
            return self._msg([self._call("finish", {"summary": "Notes written and checked; messages queued for approval."})], "Done.")
        return {"message": {"role": "assistant", "content": "Done."}, "usage": {}, "provider": "stand-in", "latency_s": 0.0}

    _last_member: str | None = None
