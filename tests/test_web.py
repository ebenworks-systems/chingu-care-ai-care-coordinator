import copy
import json

from coordinator.agent import run_agent
from coordinator.cases import showcase_case
from coordinator.standin import StandInModel
from coordinator.web import handle


def _run():
    case = showcase_case("tablet-and-knee")
    return case, run_agent(case, StandInModel(case))


def test_verify_note_refuses_a_plan_for_a_finished_act():
    case = showcase_case("ordinary")
    member = case["members"][0]["id"]
    ev = next(e for e in case["events"] if e["kind"] == "activity" and e["status"] == "done")
    bad = [{"text": "Sunja is going to take a walk.", "claim": "done", "ids": [ev["id"]]}]
    out = handle({"op": "verify_note", "case_id": "ordinary", "member_id": member, "statements": bad})
    assert out["ok"] is False and out["violations"]


def test_unknown_case_is_an_error_not_a_crash():
    try:
        handle({"op": "verify_note", "case_id": "nope", "member_id": "m-x", "statements": [{"text": "a", "claim": "done", "ids": []}]})
    except ValueError as err:
        assert "unknown case" in str(err)
    else:
        raise AssertionError("expected ValueError")


def test_queue_approve_goes_to_a_simulated_outbox_and_extends_an_intact_chain():
    case, run = _run()
    pending = run["queue"][0]["id"]
    out = handle({"op": "queue", "case_id": case["id"], "items": run["queue"], "audit": run["audit"],
                  "action": {"do": "approve", "id": pending, "member_id": "m-jiwoo"}})
    assert out["intact"] is True
    assert next(i for i in out["items"] if i["id"] == pending)["status"] == "approved"
    assert out["outbox"] and all(o["sent"] is False for o in out["outbox"])
    assert len(out["audit"]) == len(run["audit"]) + 2


def test_a_tampered_log_stops_every_action():
    case, run = _run()
    audit = copy.deepcopy(run["audit"])
    audit[2]["detail"] = {"changed": True}
    out = handle({"op": "audit", "audit": audit})
    assert out["intact"] is False and out["first_break"] == 3
    out = handle({"op": "queue", "case_id": case["id"], "items": run["queue"], "audit": audit,
                  "action": {"do": "approve", "id": run["queue"][0]["id"], "member_id": "m-jiwoo"}})
    assert "error" in out and out["first_break"] == 3


def test_an_edit_that_breaks_a_rule_is_kept_as_a_draft_not_applied():
    case, run = _run()
    item = run["queue"][0]
    out = handle({"op": "queue", "case_id": case["id"], "items": run["queue"], "audit": run["audit"],
                  "action": {"do": "edit", "id": item["id"], "member_id": "m-jiwoo", "body": "이 증상은 관절염으로 보입니다. 약을 두 배로 드세요."}})
    assert out["violations"]
    assert next(i for i in out["items"] if i["id"] == item["id"])["body"] == item["body"]
    assert out["intact"] is True


def test_the_payload_round_trips_as_json():
    case, run = _run()
    json.dumps(handle({"op": "audit", "audit": run["audit"]}))
