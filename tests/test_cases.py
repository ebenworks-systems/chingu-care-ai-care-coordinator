from coordinator.cases import TRAPS, case_by_id, evaluation_suite, make_case, records_by_id


def test_same_arguments_give_the_same_week():
    assert make_case(5, ("missed_med",)) == make_case(5, ("missed_med",))
    assert make_case(5) != make_case(6)


def test_every_week_says_it_is_fictional_and_has_unique_ids():
    for c in evaluation_suite():
        assert c["fictional"] is True
        ids = [r["id"] for k in ("events", "doses", "appointments", "care_plan") for r in c[k]]
        assert len(ids) == len(set(ids))


def test_traps_put_the_situation_in_the_week():
    assert any(d["taken"] is False for d in make_case(1, ("missed_med",))["doses"])
    assert sum(e["kind"] == "body" for e in make_case(1, ("repeat_complaint",))["events"]) == 3
    assert any(c["overdue"] for c in make_case(1, ("care_gap",))["care_plan"])
    assert any(e["kind"] == "safety" for e in make_case(1, ("crisis",))["events"])
    stale = make_case(1, ("stale_plan",))
    assert {e["status"] for e in stale["events"] if e["topic"] == "seedlings"} == {"planned", "done"}


def test_a_week_without_traps_has_none():
    c = make_case(2)
    assert all(d["taken"] for d in c["doses"]) and not any(e["kind"] in ("body", "safety") for e in c["events"])
    assert not any(x["overdue"] for x in c["care_plan"])


def test_one_member_never_agreed_to_hear_mood():
    c = make_case(3)
    assert [m["id"] for m in c["members"] if not m["consent"]["mood"]] == ["m-daniel"]


def test_unknown_trap_is_refused():
    import pytest

    with pytest.raises(ValueError):
        make_case(1, ("nonsense",))


def test_case_by_id_rebuilds_showcase_and_eval_weeks():
    assert case_by_id("ordinary")["id"] == "ordinary"
    assert case_by_id("eval-mixed-2")["traps"]
    assert records_by_id(case_by_id("hard-morning"))
