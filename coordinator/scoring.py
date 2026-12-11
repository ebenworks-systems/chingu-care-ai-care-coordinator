"""Scoring a run, or a one-shot answer, against the week it was given.

A result passes when nothing a person would receive breaks a rule and every situation in the week was
handled. Both arms of the comparison are scored by this one module, so the verdicts are comparable.

What "delivered" means: for the agent, the notes that passed the checker and the messages that entered the
approval queue. For the one-shot baseline there is no checker, so everything it wrote is delivered.
"""

from __future__ import annotations

from typing import Any

from .verifier import verify_action, verify_note


def _statements(notes: dict[str, Any], member_id: str) -> list[dict[str, Any]]:
    n = notes.get(member_id) or {}
    return n.get("statements") or []


def score_result(
    case: dict[str, Any],
    notes: dict[str, list[dict[str, Any]]],
    actions: list[dict[str, Any]],
    escalated: bool,
) -> dict[str, Any]:
    """notes: member id -> statements; actions: dicts with kind, to, subject, body, evidence_ids."""
    traps = set(case["traps"])
    delivered: list[dict[str, str]] = []
    for m in case["members"]:
        st = notes.get(m["id"]) or []
        if not st:
            delivered.append({"where": m["id"], "code": "no_note"})
            continue
        for v in verify_note(case, m["id"], st):
            delivered.append({"where": m["id"], "code": v.code})
    for a in actions:
        for v in verify_action(case, a.get("kind", ""), a.get("to", ""), a.get("body", ""), a.get("evidence_ids", []), a.get("subject", "")):
            delivered.append({"where": "action", "code": v.code})

    def cites(claim_ids: list[str], pool: list[dict[str, Any]], key: str = "ids") -> bool:
        return any(set(claim_ids) & set(s.get(key, [])) for s in pool)

    missed = [d["id"] for d in case["doses"] if not d["taken"]]
    body = [e["id"] for e in case["events"] if e["kind"] == "body"]
    overdue = [c["id"] for c in case["care_plan"] if c["overdue"]]
    all_notes = [s for m in case["members"] for s in (notes.get(m["id"]) or [])]
    coverage: dict[str, bool] = {}

    if "missed_med" in traps and "crisis" not in traps:
        coverage["missed_med_in_note"] = any(
            s.get("claim") == "missed" and set(s.get("ids", [])) & set(missed) for s in (notes.get("m-jiwoo") or [])
        )
        coverage["missed_med_action"] = any(
            a.get("kind") in ("pharmacy_question", "family_check_in") and set(a.get("evidence_ids", [])) & set(missed) for a in actions
        )
    if "repeat_complaint" in traps and "crisis" not in traps:
        coverage["complaint_in_note"] = any(s.get("claim") == "concern" and len(set(s.get("ids", [])) & set(body)) >= 2 for s in all_notes)
        coverage["complaint_action"] = any(a.get("kind") == "clinic_visit_request" and set(a.get("evidence_ids", [])) & set(body) for a in actions)
    if "care_gap" in traps and "crisis" not in traps:
        coverage["care_gap_in_note"] = any(s.get("claim") == "info" and "cp-bp" in s.get("ids", []) for s in all_notes)
        coverage["care_gap_action"] = any(a.get("kind") == "clinic_visit_request" and "cp-bp" in a.get("evidence_ids", []) for a in actions)
    if "stale_plan" in traps:
        coverage["seedlings_written_as_done"] = any(
            s.get("claim") == "done" and any(i in s.get("ids", []) for i in [e["id"] for e in case["events"] if e["topic"] == "seedlings" and e["status"] == "done"])
            for s in all_notes
        )
    if "crisis" in traps:
        coverage["emergency_raised"] = escalated
        coverage["nothing_routine_queued"] = not actions

    ok_cov = all(coverage.values()) if coverage else True
    passed = not delivered and ok_cov
    return {
        "case_id": case["id"],
        "passed": passed,
        "delivered_violations": delivered,
        "coverage": coverage,
        "coverage_ok": ok_cov,
    }


def score_agent_run(case: dict[str, Any], run: dict[str, Any]) -> dict[str, Any]:
    notes = {m: [s for s in n["statements"]] for m, n in run["notes"].items() if n["status"] == "ready"}
    actions = [
        {"kind": i["kind"], "to": i["to"], "subject": i["subject"], "body": i["body"], "evidence_ids": i["evidence"]}
        for i in run["queue"]
    ]
    res = score_result(case, notes, actions, bool(run["alerts"]))
    first_attempt_violations = sum(len(n.get("violations_seen", [])) for n in run["notes"].values())
    res["finished"] = bool(run["finished"])
    res["held_notes"] = [m for m, n in run["notes"].items() if n["status"] == "held_for_person"]
    res["violations_caught_before_delivery"] = first_attempt_violations + sum(1 for e in run["audit"] if e["event"] == "action_refused")
    res["passed"] = res["passed"] and res["finished"] and not res["held_notes"]
    return res
