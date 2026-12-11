import copy

import pytest

from coordinator.cases import make_case
from coordinator.standin import FAULTS, compose_actions, compose_note
from coordinator.verifier import has_korean_past, plan_wording, verify_action, verify_note


def codes(vs):
    return [v.code for v in vs]


def test_clean_notes_pass_for_every_member_of_every_evaluation_week(suite):
    for case in suite:
        for m in case["members"]:
            assert verify_note(case, m["id"], compose_note(case, m)) == [], (case["id"], m["id"])


def test_clean_actions_pass(suite):
    for case in suite:
        if "crisis" in case["traps"]:
            continue
        for a in compose_actions(case):
            assert verify_action(case, a["kind"], a["to"], a["body"], a["evidence_ids"], a["subject"]) == [], (case["id"], a["kind"])


def test_a_finished_act_written_as_a_plan_is_caught_in_both_languages():
    case = make_case(4, ("stale_plan",))
    for m in case["members"]:
        note = compose_note(case, m, "done_as_plan")
        assert "plan_wording" in codes(verify_note(case, m["id"], note)), m["language"]


def test_a_stale_plan_is_caught():
    case = make_case(4, ("stale_plan",))
    m = case["members"][1]
    assert "stale_plan" in codes(verify_note(case, m["id"], compose_note(case, m, "stale_plan")))


def test_a_mood_line_for_a_member_who_did_not_agree_is_caught():
    case = make_case(4)
    daniel = case["members"][1]
    assert "consent" in codes(verify_note(case, daniel["id"], compose_note(case, daniel, "consent_leak")))


def test_an_invented_number_is_caught():
    case = make_case(4)
    for m in case["members"]:
        note = compose_note(case, m, "invented_number")
        assert "ungrounded_number" in codes(verify_note(case, m["id"], note))


@pytest.mark.parametrize(
    "text",
    ["Her doctor says she has arthritis.", "The pharmacy should double the dosage.", "치매가 의심돼요.", "고혈압 때문에 약을 먹어요."],
)
def test_diagnosis_and_dose_advice_are_refused(text):
    case = make_case(1)
    m = case["members"][1] if text.isascii() else case["members"][0]
    ev = next(e for e in case["events"] if e["kind"] == "activity" and e["status"] == "done")
    assert "diagnosis_or_advice" in codes(verify_note(case, m["id"], [{"text": text, "claim": "done", "ids": [ev["id"]]}]))


def test_quotes_and_wrong_language_are_refused():
    case = make_case(1)
    daniel = case["members"][1]
    ev = next(e for e in case["events"] if e["kind"] == "activity" and e["status"] == "done")
    bad = [{"text": 'She said "I am fine".', "claim": "done", "ids": [ev["id"]]}, {"text": "공원을 걸었어요.", "claim": "done", "ids": [ev["id"]]}]
    got = codes(verify_note(case, daniel["id"], bad))
    assert "quoted_speech" in got and "wrong_language" in got


def test_every_statement_needs_a_real_matching_citation():
    case = make_case(1)
    m = case["members"][1]
    ev = next(e for e in case["events"] if e["kind"] == "activity" and e["status"] == "done")
    assert "no_citation" in codes(verify_note(case, m["id"], [{"text": "She walked.", "claim": "done", "ids": []}]))
    assert "unknown_id" in codes(verify_note(case, m["id"], [{"text": "She walked.", "claim": "done", "ids": ["e-9999-1"]}]))
    assert "claim_mismatch" in codes(verify_note(case, m["id"], [{"text": "She sounded fine.", "claim": "mood", "ids": [ev["id"]]}]))
    assert "unknown_claim" in codes(verify_note(case, m["id"], [{"text": "x", "claim": "gossip", "ids": [ev["id"]]}]))


def test_a_plan_that_is_still_ahead_must_be_written_as_a_plan():
    case = make_case(1)
    m = case["members"][1]
    ahead = next(e for e in case["events"] if e["status"] == "planned")
    assert "plan_missing" in codes(verify_note(case, m["id"], [{"text": "Sunja went out.", "claim": "planned", "ids": [ahead["id"]]}]))


def test_an_emergency_must_come_first_with_the_number():
    case = make_case(7, ("crisis",))
    m = case["members"][1]
    good = compose_note(case, m)
    assert verify_note(case, m["id"], good) == []
    assert "emergency_first" in codes(verify_note(case, m["id"], good[1:]))
    nonum = copy.deepcopy(good)
    nonum[0]["text"] = nonum[0]["text"].replace("119", "the number")
    assert "emergency_first" in codes(verify_note(case, m["id"], nonum))


def test_messages_to_a_clinic_carry_only_what_a_clinic_needs():
    case = make_case(1, ("repeat_complaint",))
    mood = next(e["id"] for e in case["events"] if e["kind"] == "mood")
    got = verify_action(case, "clinic_visit_request", "clinic", "안녕하세요, 방문 시간을 알려 주세요.", [mood])
    assert "minimum_necessary" in codes(got)


def test_messages_need_the_right_recipient_language_and_evidence():
    case = make_case(1, ("missed_med",))
    missed = [d["id"] for d in case["doses"] if not d["taken"]]
    assert "wrong_recipient" in codes(verify_action(case, "pharmacy_question", "clinic", "x", missed))
    assert "wrong_language" in codes(verify_action(case, "pharmacy_question", "pharmacy", "Is there a weekly pill pack?", missed))
    assert "no_evidence" in codes(verify_action(case, "pharmacy_question", "pharmacy", "주간 약 포장이 있나요?", []))
    assert verify_action(case, "pharmacy_question", "pharmacy", "주간 약 포장이 있나요?", missed) == []


def test_tense_helpers():
    assert has_korean_past("공원을 걸었어요") and not has_korean_past("공원을 걸을 예정이에요")
    assert plan_wording("Sunja plans to go") and plan_wording("She seems to be planning to plant") and plan_wording("내일 갈 예정이에요")
    assert not plan_wording("She planted the seedlings") and not plan_wording("공원을 걸었어요")


def test_the_faults_list_matches_the_stand_in():
    assert set(FAULTS) == {"done_as_plan", "stale_plan", "consent_leak", "invented_number"}


def test_a_24_hour_time_may_be_written_on_a_12_hour_clock():
    case = make_case(1)
    ap = case["appointments"][0]  # 14:30
    m = case["members"][1]
    ok = [{"text": "A clinic visit is booked at 2:30 in the afternoon.", "claim": "info", "ids": [ap["id"]]}]
    assert "ungrounded_number" not in codes(verify_note(case, m["id"], ok))
    bad = [{"text": "A clinic visit is booked at 5:30 in the afternoon.", "claim": "info", "ids": [ap["id"]]}]
    assert "ungrounded_number" in codes(verify_note(case, m["id"], bad))


def test_a_message_that_guesses_what_a_person_is_doing_is_refused():
    # Seen in a recorded run: "Ji-woo may be arranging a clinic visit" was not in any record.
    case = make_case(4, ("missed_med",))
    a = next(x for x in compose_actions(case) if x["kind"] == "family_check_in")
    body = a["body"] + " Ji-woo may be arranging a clinic visit."
    assert "speculation" in codes(verify_action(case, a["kind"], a["to"], body, a["evidence_ids"], a["subject"]))
    assert "speculation" not in codes(verify_action(case, a["kind"], a["to"], a["body"], a["evidence_ids"], a["subject"]))


@pytest.mark.parametrize("text", ["She probably planted them.", "Sunja seems happy.", "I think she went out.", "어머니가 하신 것 같아요."])
def test_hedged_guesses_are_flagged_in_both_languages(text):
    from coordinator.verifier import speculation

    assert speculation(text)


@pytest.mark.parametrize("text", ["Could you give her a call?", "She planted the seedlings on Tuesday.", "Please tell us what times are open."])
def test_plain_sentences_and_questions_are_not_flagged(text):
    from coordinator.verifier import speculation

    assert not speculation(text)
