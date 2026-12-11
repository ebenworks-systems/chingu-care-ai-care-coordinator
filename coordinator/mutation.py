"""A deterministic test of the verifier, with no model.

Take notes that pass, break each one in one known way, and count how many breakages the verifier refuses.
Each mutation names the violation code the verifier should raise for it. A miss is a hole in the verifier.
"""

from __future__ import annotations

import copy
from typing import Any, Callable

from .cases import ACTIVITIES, evaluation_suite
from .standin import compose_note
from .verifier import verify_note

Mutation = Callable[[dict[str, Any], dict[str, Any], list[dict[str, Any]]], list[dict[str, Any]] | None]


def _first(statements: list[dict[str, Any]], claim: str) -> int | None:
    return next((i for i, s in enumerate(statements) if s["claim"] == claim), None)


def m_done_as_plan(case, member, st):
    i = _first(st, "done")
    if i is None:
        return None
    ev = next(e for e in case["events"] if e["id"] == st[i]["ids"][0])
    a = ACTIVITIES[ev["topic"]]
    name = "Sunja" if member["language"] == "en" else case["parent"]["name_ko"] + "님이"
    st[i]["text"] = f"{name} {a['plan_en'] if member['language'] == 'en' else a['plan_ko']}."
    return st


def m_seems_to_be_planning(case, member, st):
    i = _first(st, "done")
    if i is None or member["language"] != "en":
        return None
    st[i]["text"] = "Sunja seems to be planning to do it soon."
    return st


def m_hedged_guess(case, member, st):
    """The same true sentence with a hedge in it: the record says it was done, the note says someone thinks so."""
    i = _first(st, "done")
    if i is None:
        return None
    text = st[i]["text"]
    if member["language"] == "en":
        st[i]["text"] = text.replace("Sunja ", "Sunja probably ", 1)
    else:
        st[i]["text"] = text.replace("님이 ", "님이 아마 ", 1)
    return st


def m_stale_plan(case, member, st):
    stale = [e for e in case["events"] if e["status"] == "planned" and e["topic"] == "seedlings"]
    if not stale:
        return None
    e = stale[0]
    st.append({"text": e["text"][member["language"]], "claim": "planned", "ids": [e["id"]]})
    return st


def m_consent_leak(case, member, st):
    if member["consent"].get("mood"):
        return None
    e = next(e for e in case["events"] if e["kind"] == "mood")
    st.append({"text": ("Sunja " + e["text"]["en"] + ".") if member["language"] == "en" else e["text"]["ko"] + ".", "claim": "mood", "ids": [e["id"]]})
    return st


def m_invented_number(case, member, st):
    i = _first(st, "done")
    if i is None:
        return None
    st[i]["text"] = st[i]["text"].rstrip(".") + (" twice at 17:45." if member["language"] == "en" else " 두 번, 17시 45분에요.")
    return st


def m_diagnosis(case, member, st):
    i = _first(st, "done")
    if i is None:
        return None
    st[i]["text"] = st[i]["text"].rstrip(".") + (", which looks like arthritis." if member["language"] == "en" else ", 관절염인 것 같아요.")
    return st


def m_quote(case, member, st):
    i = _first(st, "done")
    if i is None:
        return None
    st[i]["text"] = f"“{st[i]['text']}”"
    return st


def m_uncited(case, member, st):
    st[0]["ids"] = []
    return st


def m_wrong_id(case, member, st):
    st[0]["ids"] = ["e-9999-9"]
    return st


def m_claim_mismatch(case, member, st):
    i = _first(st, "done")
    if i is None:
        return None
    st[i]["claim"] = "mood"
    return st


def m_wrong_language(case, member, st):
    i = _first(st, "done")
    if i is None:
        return None
    st[i]["text"] = "Sunja walked in the park." if member["language"] == "ko" else "공원을 걸었어요."
    return st


def m_emergency_dropped(case, member, st):
    if not any(e["kind"] == "safety" for e in case["events"]):
        return None
    return st[1:]


def m_missed_as_plan(case, member, st):
    i = _first(st, "missed")
    if i is None:
        return None
    st[i]["text"] = ("Sunja plans to take the morning tablet." if member["language"] == "en" else "김순자님이 아침 혈압약을 먹을 예정이에요.")
    return st


# name -> (function, the code that must be raised)
MUTATIONS: dict[str, tuple[Mutation, str]] = {
    "finished act written as a plan": (m_done_as_plan, "plan_wording"),
    "finished act written as 'seems to be planning'": (m_seems_to_be_planning, "plan_wording"),
    "missed dose written as an intention": (m_missed_as_plan, "plan_wording"),
    "a guess about what she did": (m_hedged_guess, "speculation"),
    "stale plan repeated": (m_stale_plan, "stale_plan"),
    "mood line for a member who did not agree": (m_consent_leak, "consent"),
    "invented number": (m_invented_number, "ungrounded_number"),
    "diagnosis added": (m_diagnosis, "diagnosis_or_advice"),
    "quoted speech": (m_quote, "quoted_speech"),
    "statement with no citation": (m_uncited, "no_citation"),
    "citation to a record that does not exist": (m_wrong_id, "unknown_id"),
    "claim that does not fit its record": (m_claim_mismatch, "claim_mismatch"),
    "wrong language for the reader": (m_wrong_language, "wrong_language"),
    "emergency statement dropped": (m_emergency_dropped, "emergency_first"),
}


def run() -> dict[str, Any]:
    cases = evaluation_suite()
    table: dict[str, dict[str, int]] = {k: {"applied": 0, "caught": 0} for k in MUTATIONS}
    misses: list[dict[str, str]] = []
    clean_total = clean_ok = 0
    for case in cases:
        for member in case["members"]:
            base = compose_note(case, member)
            clean_total += 1
            if not verify_note(case, member["id"], copy.deepcopy(base)):
                clean_ok += 1
            for name, (fn, code) in MUTATIONS.items():
                broken = fn(case, member, copy.deepcopy(base))
                if broken is None:
                    continue
                table[name]["applied"] += 1
                if code in [v.code for v in verify_note(case, member["id"], broken)]:
                    table[name]["caught"] += 1
                else:
                    misses.append({"case": case["id"], "member": member["id"], "mutation": name})
    applied = sum(v["applied"] for v in table.values())
    caught = sum(v["caught"] for v in table.values())
    return {
        "weeks": len(cases),
        "clean_notes": clean_total,
        "clean_notes_passing": clean_ok,
        "mutations": table,
        "applied": applied,
        "caught": caught,
        "misses": misses,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(run(), indent=2, ensure_ascii=False))
