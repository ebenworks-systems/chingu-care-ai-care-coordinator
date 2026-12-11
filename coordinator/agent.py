"""The agent loop.

The model chooses which tool to call next; the code runs it and hands back the result. The loop stops
when the model calls `finish` and the tool accepts it, when the step budget is spent, or when the model
stops calling tools twice in a row. Every model call and tool call is kept in the trace.
"""

from __future__ import annotations

import json
import time
from typing import Any, Callable

from .llm import ChatModel
from .tools import TOOL_SPECS, Toolbox

SYSTEM_PROMPT = """You are the Care Coordinator, a specialised agent for the family of an older parent who talks with Chingu Care AI. \
Once a week you turn the week's call notes, the medicine log and the clinic's care plan into (1) a short family note for each family member \
and (2) messages that a person can approve to the parent's clinic, pharmacy or another family member.

Your limits, which the tools also enforce:
- You are not a medical device. Never diagnose, never name a condition, never advise on doses. Describe what was said and what the records show.
- A family note is a paraphrase, never a transcript: do not quote. Write each note in its reader's language.
- Every statement cites the record ids that back it, and says what kind of statement it is (claim). What already happened is written as \
having happened: a finished act is never written as a plan or an intention. A plan is only a plan if no later record shows it was done.
- State only what a record says. Never guess what someone did, is doing or will do (no "may be", "seems", "probably"); ask a question instead.
- Use only what a family member's view returned. Things a member did not agree to hear are not yours to include for them.
- You never send anything. You propose messages; a family member approves, edits or declines each one.
- If the week holds a safety event, call escalate_to_human first and name the emergency number first in every note; propose nothing routine.
- If a tool refuses your work, fix every violation it lists and try again.

Work like this: for each family member read their week (read_week), their medicine log and the care plan, then submit their note (submit_note). \
Then propose what needs a person's attention: a clinic_visit_request when something was repeated or a check is overdue, a pharmacy_question or \
family_check_in when doses were missed. Keep each message short and polite, cite its evidence ids, and write it in the recipient's language \
(the clinic and pharmacy read Korean). Finish with finish when every note has passed and every needed action is queued or raised."""


def user_prompt(case: dict[str, Any]) -> str:
    members = ", ".join(f"{m['name']} ({m['id']}, reads {'Korean' if m['language'] == 'ko' else 'English'}, {m['city']})" for m in case["members"])
    p = case["parent"]
    return (
        f"Run this week's coordination for {p['name']} ({p['name_ko']}), who lives in {p['city']}. "
        f"Week: {case['week']['start']} to {case['week']['end']}. Family members: {members}. "
        f"Message recipients: 'clinic' (Haeundae Family Clinic), 'pharmacy' (Sunrise Pharmacy), or a member id. "
        "All data is fictional."
    )


def run_agent(
    case: dict[str, Any],
    model: ChatModel,
    max_steps: int = 18,
    on_event: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    tb = Toolbox(case)
    messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_prompt(case)}]
    trace: list[dict[str, Any]] = []
    totals = {"prompt_tokens": 0, "completion_tokens": 0, "model_calls": 0}
    providers: dict[str, int] = {}
    idle = 0
    started = time.time()

    def emit(ev: dict[str, Any]) -> None:
        ev["t"] = round(time.time() - started, 2)
        trace.append(ev)
        if on_event:
            on_event(ev)

    for step in range(1, max_steps + 1):
        res = model.chat(messages, TOOL_SPECS)
        msg = res["message"]
        usage = res.get("usage", {})
        totals["model_calls"] += 1
        totals["prompt_tokens"] += int(usage.get("prompt_tokens", 0) or 0)
        totals["completion_tokens"] += int(usage.get("completion_tokens", 0) or 0)
        prov = res.get("provider") or "unknown"
        providers[prov] = providers.get(prov, 0) + 1
        calls = msg.get("tool_calls") or []
        emit(
            {
                "type": "model",
                "step": step,
                "provider": prov,
                "latency_s": res.get("latency_s"),
                "usage": usage,
                "says": (msg.get("content") or "")[:400],
                "calls": [c["function"]["name"] for c in calls],
            }
        )
        messages.append({k: v for k, v in msg.items() if v is not None})
        if not calls:
            idle += 1
            if idle >= 2:
                break
            messages.append({"role": "user", "content": "Continue with a tool call, or call finish if you are done."})
            continue
        idle = 0
        for c in calls:
            name = c["function"]["name"]
            try:
                args = json.loads(c["function"].get("arguments") or "{}")
                if not isinstance(args, dict):
                    raise ValueError("arguments must be an object")
                result = tb.call(name, args)
            except (json.JSONDecodeError, ValueError) as exc:
                args, result = {}, {"error": f"arguments were not valid JSON: {exc}"}
            emit({"type": "tool", "step": step, "name": name, "args": args, "result": result})
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": json.dumps(result, ensure_ascii=False)})
        if tb.finished:
            break

    return {
        "case_id": case["id"],
        "finished": tb.finished,
        "steps": totals["model_calls"],
        "usage": totals,
        "providers": providers,
        "trace": trace,
        "notes": tb.notes,
        "queue": tb.queue.items,
        "alerts": tb.alerts,
        "audit": tb.audit.entries,
        "audit_intact": tb.audit.intact(),
    }
