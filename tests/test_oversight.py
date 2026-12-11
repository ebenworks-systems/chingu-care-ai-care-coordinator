import pytest

from coordinator.cases import make_case
from coordinator.oversight import ApprovalQueue, AuditLog


def queue_with_one():
    case = make_case(1, ("missed_med",))
    audit = AuditLog()
    q = ApprovalQueue(case, audit)
    missed = [d["id"] for d in case["doses"] if not d["taken"]]
    item = q.propose("pharmacy_question", "pharmacy", "복용 알림 문의", "주간 약 포장이 있나요?", missed)
    return case, audit, q, item


def test_nothing_is_sent_even_after_approval():
    _, _, q, item = queue_with_one()
    assert item["status"] == "pending" and q.outbox == []
    q.approve(item["id"], "m-jiwoo")
    assert q.outbox and all(o["sent"] is False for o in q.outbox)


def test_an_edit_is_checked_again_and_a_bad_edit_is_not_kept():
    _, _, q, item = queue_with_one()
    bad = q.edit(item["id"], "m-daniel", "Is there a weekly pill pack?")
    assert bad and item["body"] == "주간 약 포장이 있나요?"
    ok = q.edit(item["id"], "m-daniel", "주간 약 포장과 복용 알림이 있는지 궁금합니다.")
    assert ok == [] and "복용 알림" in item["body"]


def test_decline_keeps_the_reason_and_a_decided_item_cannot_change():
    _, _, q, item = queue_with_one()
    q.decline(item["id"], "m-jiwoo", "I will ask her myself")
    assert item["status"] == "declined" and item["reason"] == "I will ask her myself"
    with pytest.raises(ValueError):
        q.approve(item["id"], "m-jiwoo")


def test_only_a_member_of_the_circle_may_decide():
    _, _, q, item = queue_with_one()
    with pytest.raises(KeyError):
        q.approve(item["id"], "m-stranger")


def test_the_audit_log_detects_a_changed_or_removed_entry():
    _, audit, q, item = queue_with_one()
    q.approve(item["id"], "m-jiwoo")
    assert audit.intact()
    audit.entries[0]["detail"]["kind"] = "something else"
    assert not audit.intact()
    audit2 = AuditLog()
    for i in range(3):
        audit2.add("a", "e", {"i": i})
    del audit2.entries[1]
    assert not audit2.intact()
