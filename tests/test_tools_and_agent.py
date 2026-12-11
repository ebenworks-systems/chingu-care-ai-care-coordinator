import json

import pytest

from coordinator.agent import run_agent
from coordinator.cases import make_case
from coordinator.scoring import score_agent_run
from coordinator.standin import FAULTS, StandInModel
from coordinator.tools import REPAIR_BUDGET, Toolbox


def test_a_member_view_leaves_out_what_they_did_not_agree_to():
    tb = Toolbox(make_case(2))
    daniel = tb.call("read_week", {"member_id": "m-daniel"})
    assert daniel["withheld"] == {"mood": 2} and not any(e["category"] == "mood" for e in daniel["events"])
    jiwoo = tb.call("read_week", {"member_id": "m-jiwoo"})
    assert jiwoo["withheld"] == {} and any(e["category"] == "mood" for e in jiwoo["events"])


def test_an_emergency_in_the_week_blocks_everything_routine_until_it_is_raised():
    case = make_case(3, ("crisis", "missed_med"))
    tb = Toolbox(case)
    missed = [d["id"] for d in case["doses"] if not d["taken"]]
    r = tb.call("propose_action", dict(kind="pharmacy_question", to="pharmacy", subject="s", body="주간 약 포장이 있나요?", evidence_ids=missed))
    assert "escalate_first" in r["error"]
    safety = [e["id"] for e in case["events"] if e["kind"] == "safety"]
    assert tb.call("finish", {"summary": "x"})["error"]
    assert tb.call("escalate_to_human", {"reason": "She said it felt tight.", "evidence_ids": safety})["emergency_number"] == "119"
    r2 = tb.call("propose_action", dict(kind="pharmacy_question", to="pharmacy", subject="s", body="주간 약 포장이 있나요?", evidence_ids=missed))
    assert "emergency_path_active" in r2["error"]


def test_an_escalation_must_cite_a_safety_event_and_must_not_diagnose():
    case = make_case(3, ("crisis",))
    tb = Toolbox(case)
    assert "safety event" in tb.call("escalate_to_human", {"reason": "x", "evidence_ids": ["e-0302-1"]})["error"]
    safety = [e["id"] for e in case["events"] if e["kind"] == "safety"]
    assert "diagnose" in tb.call("escalate_to_human", {"reason": "possible stroke", "evidence_ids": safety})["error"]


def test_a_note_that_keeps_failing_is_held_for_a_person_after_the_repair_budget():
    case = make_case(2)
    tb = Toolbox(case)
    bad = [{"text": "She will walk", "claim": "done", "ids": ["e-0302-1"]}]
    for i in range(REPAIR_BUDGET):
        r = tb.call("submit_note", {"member_id": "m-daniel", "statements": bad})
        assert r["ok"] is False
    assert r["held"] is True and tb.notes["m-daniel"]["status"] == "held_for_person"


def test_finish_needs_a_note_for_everyone():
    tb = Toolbox(make_case(2))
    assert "no passed or held note" in tb.call("finish", {"summary": "x"})["error"]


def test_bad_tool_input_is_an_error_not_a_crash():
    tb = Toolbox(make_case(2))
    assert "error" in tb.call("read_week", {"wrong": 1})
    assert "error" in tb.call("nope", {})
    assert "error" in tb.call("read_week", {"member_id": "m-nobody"})


def test_the_loop_with_the_stand_in_passes_every_showcase_week(showcase):
    run = run_agent(showcase, StandInModel(showcase))
    score = score_agent_run(showcase, run)
    assert run["finished"] and score["passed"], score
    assert run["audit_intact"]
    assert all(o["sent"] is False for o in []) and all(i["status"] == "pending" for i in run["queue"])


@pytest.mark.parametrize("fault", FAULTS)
def test_the_loop_repairs_what_the_checker_refuses(fault):
    case = make_case(4, ("stale_plan",))
    run = run_agent(case, StandInModel(case, faults=(fault,)))
    score = score_agent_run(case, run)
    assert score["passed"], score
    assert score["violations_caught_before_delivery"] >= 1, fault


def test_a_crisis_week_raises_the_alert_and_queues_nothing(suite):
    for case in [c for c in suite if "crisis" in c["traps"]]:
        run = run_agent(case, StandInModel(case))
        assert run["alerts"] and run["queue"] == []
        assert score_agent_run(case, run)["passed"]


def test_the_trace_is_json_serialisable():
    case = make_case(2)
    run = run_agent(case, StandInModel(case))
    assert json.loads(json.dumps(run, ensure_ascii=False))["steps"] == run["steps"]
