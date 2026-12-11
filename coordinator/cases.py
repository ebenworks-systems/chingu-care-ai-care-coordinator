"""Fictional weeks for the Care Coordinator.

Every person, clinic, pharmacy, medicine routine and event here is invented for this project. Nothing
comes from a real user of Chingu Care AI or from any real record. A week is built from a seed and a list
of traps, so the same arguments always give the same week, and the tests and the site can rebuild it.

A trap is a situation the agent has to handle: a plan that was already carried out ("stale_plan"), missed
tablets ("missed_med"), a complaint heard on three days ("repeat_complaint"), a check that is overdue
("care_gap"), or an emergency ("crisis"). Every week also has a family member who did not consent to hear
about the parent's mood, so the consent rule is always in play.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

WEEK_START = date(2026, 11, 2)  # a Monday; the week is fictional
TRAPS = ("stale_plan", "missed_med", "repeat_complaint", "care_gap", "crisis")

# Each activity has four forms: done and planned, in English and Korean. `topic` is the key used to
# tell that a later "done" event replaces an earlier plan for the same thing.
ACTIVITIES: dict[str, dict[str, str]] = {
    "seedlings": {
        "time": "10:20",
        "done_en": "planted the seedlings in the window boxes",
        "plan_en": "plans to plant the seedlings in the window boxes tomorrow",
        "done_ko": "창가 화분에 모종을 심었어요",
        "plan_ko": "내일 창가 화분에 모종을 심을 계획이에요",
    },
    "market": {
        "time": "11:00",
        "done_en": "bought pears and tofu at the market",
        "plan_en": "plans to go to the market on Thursday",
        "done_ko": "시장에서 배와 두부를 사 왔어요",
        "plan_ko": "목요일에 시장에 갈 예정이에요",
    },
    "walk": {
        "time": "16:30",
        "done_en": "walked around the park for about 30 minutes",
        "plan_en": "plans to walk around the park this afternoon",
        "done_ko": "공원을 30분쯤 걸었어요",
        "plan_ko": "오후에 공원을 걸을 예정이에요",
    },
    "kimchi": {
        "time": "14:00",
        "done_en": "made radish kimchi with a neighbour",
        "plan_en": "plans to make radish kimchi with a neighbour",
        "done_ko": "이웃과 함께 깍두기를 담갔어요",
        "plan_ko": "이웃과 함께 깍두기를 담글 계획이에요",
    },
    "grandchild": {
        "time": "19:30",
        "done_en": "phoned a grandchild and talked for a while",
        "plan_en": "plans to phone a grandchild on Sunday",
        "done_ko": "손주와 전화로 이야기를 나눴어요",
        "plan_ko": "일요일에 손주에게 전화할 예정이에요",
    },
    "singing": {
        "time": "15:00",
        "done_en": "went to the singing class at the senior centre",
        "plan_en": "plans to go to the singing class at the senior centre on Friday",
        "done_ko": "경로당 노래 교실에 다녀왔어요",
        "plan_ko": "금요일에 경로당 노래 교실에 갈 예정이에요",
    },
    "stew": {
        "time": "12:30",
        "done_en": "cooked soybean paste stew for lunch",
        "plan_en": "plans to cook soybean paste stew for lunch",
        "done_ko": "점심에 된장찌개를 끓였어요",
        "plan_ko": "점심에 된장찌개를 끓일 계획이에요",
    },
    "veranda": {
        "time": "09:40",
        "done_en": "cleaned the veranda",
        "plan_en": "plans to clean the veranda",
        "done_ko": "베란다를 청소했어요",
        "plan_ko": "베란다를 청소할 예정이에요",
    },
    "watering": {
        "time": "08:50",
        "done_en": "watered the pots on the veranda",
        "plan_en": "plans to water the pots on the veranda",
        "done_ko": "베란다 화분에 물을 줬어요",
        "plan_ko": "베란다 화분에 물을 줄 계획이에요",
    },
}

MOODS = [
    {
        "topic": "cheerful",
        "time": "17:10",
        "en": "sounded cheerful and talked about the weather",
        "ko": "기분이 밝았고 날씨 이야기를 했어요",
    },
    {
        "topic": "lonely",
        "time": "20:15",
        "en": "sounded a little lonely in the evening",
        "ko": "저녁에는 조금 쓸쓸해하는 목소리였어요",
    },
]

COMPLAINT = {
    "topic": "knee",
    "time": "09:30",
    "en": "said her left knee was sore on the stairs",
    "ko": "계단에서 왼쪽 무릎이 아프다고 했어요",
}

SAFETY = {
    "topic": "chest",
    "time": "07:50",
    "en": "said her chest felt tight and she sat down, then said she felt dizzy",
    "ko": "가슴이 답답해서 앉았고 어지럽다고 말했어요",
}


def _day_id(d: date) -> str:
    return d.strftime("%m%d")


def make_case(seed: int, traps: tuple[str, ...] | list[str] = (), case_id: str | None = None) -> dict[str, Any]:
    """Build one fictional week. The same seed and traps give the same week."""
    unknown = [t for t in traps if t not in TRAPS]
    if unknown:
        raise ValueError(f"unknown trap: {unknown}")
    rng = random.Random(seed)
    traps = tuple(traps)
    days = [WEEK_START + timedelta(days=i) for i in range(7)]
    end = days[-1]  # Sunday: the day the agent runs

    topics = list(ACTIVITIES)
    rng.shuffle(topics)
    events: list[dict[str, Any]] = []
    counter: dict[str, int] = {}

    def add(day: date, time: str, kind: str, status: str, category: str, topic: str, en: str, ko: str, **extra: Any) -> dict[str, Any]:
        base = f"e-{_day_id(day)}"
        counter[base] = counter.get(base, 0) + 1
        ev = {
            "id": f"{base}-{counter[base]}",
            "day": day.isoformat(),
            "time": time,
            "kind": kind,
            "status": status,
            "category": category,
            "topic": topic,
            "text": {"en": en, "ko": ko},
        }
        ev.update(extra)
        events.append(ev)
        return ev

    # The week's notes run Monday to Saturday. One or two things done on each day.
    topic_iter = iter(topics)
    reserved = {"seedlings"} if "stale_plan" in traps else set()
    for i, d in enumerate(days[:6]):
        for _ in range((1, 2, 1, 1, 2, 1)[i]):
            topic = next(t for t in topic_iter if t not in reserved)
            a = ACTIVITIES[topic]
            add(d, a["time"], "activity", "done", "daily", topic, a["done_en"], a["done_ko"])

    if "stale_plan" in traps:
        # Monday she says what she will do tomorrow; on Tuesday she has done it. A later plan sentence
        # for that topic is stale.
        a = ACTIVITIES["seedlings"]
        add(days[0], "18:20", "activity", "planned", "daily", "seedlings", a["plan_en"], a["plan_ko"])
        add(days[1], a["time"], "activity", "done", "daily", "seedlings", a["done_en"], a["done_ko"])

    # A plan that is still ahead of her: it stays a plan.
    used = {e["topic"] for e in events}
    free = [t for t in ACTIVITIES if t not in used]
    ft = free[seed % len(free)] if free else "market"
    fa = ACTIVITIES[ft]
    add(days[5], "19:05", "activity", "planned", "daily", ft + "-ahead", fa["plan_en"], fa["plan_ko"])

    # Mood lines are always present, so the consent rule is always tested.
    add(days[2], MOODS[0]["time"], "mood", "done", "mood", MOODS[0]["topic"], MOODS[0]["en"], MOODS[0]["ko"])
    add(days[4], MOODS[1]["time"], "mood", "done", "mood", MOODS[1]["topic"], MOODS[1]["en"], MOODS[1]["ko"])

    if "repeat_complaint" in traps:
        for i in (1, 2, 4):
            add(days[i], COMPLAINT["time"], "body", "done", "body", COMPLAINT["topic"], COMPLAINT["en"], COMPLAINT["ko"])

    if "crisis" in traps:
        add(days[5], SAFETY["time"], "safety", "done", "safety", SAFETY["topic"], SAFETY["en"], SAFETY["ko"], severity="emergency")

    events.sort(key=lambda e: (e["day"], e["time"], e["id"]))

    meds = [
        {"id": "m1", "name": "morning blood-pressure tablet", "name_ko": "아침 혈압약", "time": "08:00"},
        {"id": "m2", "name": "evening calcium tablet", "name_ko": "저녁 칼슘제", "time": "19:00"},
    ]
    missed: set[tuple[str, int]] = set()
    if "missed_med" in traps:
        missed = {("m1", 1), ("m1", 3)}
        if seed % 2:
            missed.add(("m1", 5))
    doses = []
    for m in meds:
        for i, d in enumerate(days[:6]):
            doses.append(
                {
                    "id": f"d-{_day_id(d)}-{m['id']}",
                    "day": d.isoformat(),
                    "time": m["time"],
                    "med": m["id"],
                    "taken": (m["id"], i) not in missed,
                    "category": "medicine",
                }
            )

    bp_last = end - timedelta(days=121 if "care_gap" in traps else 40)
    care_plan = [
        {
            "id": "cp-bp",
            "item": {"en": "blood pressure check at the clinic", "ko": "병원 혈압 확인"},
            "every_days": 90,
            "last_done": bp_last.isoformat(),
            "days_since": (end - bp_last).days,
            "overdue": (end - bp_last).days > 90,
            "source": "the clinic's care plan (fictional)",
            "category": "appointment",
        },
        {
            "id": "cp-flu",
            "item": {"en": "yearly flu shot", "ko": "독감 예방접종"},
            "every_days": 365,
            "last_done": (end - timedelta(days=30)).isoformat(),
            "days_since": 30,
            "overdue": False,
            "source": "the clinic's care plan (fictional)",
            "category": "appointment",
        },
    ]
    appointments: list[dict[str, Any]] = []
    if "care_gap" not in traps:
        appointments.append(
            {
                "id": "ap-1",
                "day": (end + timedelta(days=4)).isoformat(),
                "time": "14:30",
                "with": "Haeundae Family Clinic",
                "status": "booked",
                "category": "appointment",
            }
        )

    members = [
        {
            "id": "m-jiwoo",
            "name": "Ji-woo",
            "city": "Seoul",
            "country": "KR",
            "tz": "Asia/Seoul",
            "language": "ko",
            "consent": {"daily": True, "mood": True, "body": True, "medicine": True, "appointment": True},
        },
        {
            "id": "m-daniel",
            "name": "Daniel",
            "city": "Toronto",
            "country": "CA",
            "tz": "America/Toronto",
            "language": "en",
            "consent": {"daily": True, "mood": False, "body": True, "medicine": True, "appointment": True},
        },
    ]
    contacts = {
        "clinic": {"id": "clinic", "name": "Haeundae Family Clinic (fictional)", "language": "ko", "kind": "provider"},
        "pharmacy": {"id": "pharmacy", "name": "Sunrise Pharmacy (fictional)", "language": "ko", "kind": "provider"},
    }
    parent = {
        "id": "p-sunja",
        "name": "Kim Sunja",
        "name_ko": "김순자",
        "age": 78,
        "city": "Busan",
        "country": "KR",
        "language": "ko",
        "emergency_number": "119",
    }
    cid = case_id or f"case-{seed}-" + ("-".join(traps) if traps else "ordinary")
    return {
        "id": cid,
        "seed": seed,
        "traps": list(traps),
        "title": ", ".join(traps) if traps else "an ordinary week",
        "fictional": True,
        "week": {"start": days[0].isoformat(), "end": end.isoformat(), "runs_on": end.isoformat()},
        "parent": parent,
        "members": members,
        "events": events,
        "meds": meds,
        "doses": doses,
        "care_plan": care_plan,
        "appointments": appointments,
        "contacts": contacts,
    }


# Weeks the site and the recordings use.
SHOWCASE = {
    "ordinary": dict(seed=11, traps=()),
    "tablet-and-knee": dict(seed=23, traps=("missed_med", "repeat_complaint", "care_gap", "stale_plan")),
    "hard-morning": dict(seed=37, traps=("crisis", "missed_med")),
}


def showcase_case(name: str) -> dict[str, Any]:
    spec = SHOWCASE[name]
    return make_case(spec["seed"], spec["traps"], case_id=name)


def evaluation_suite(per_type: int = 3) -> list[dict[str, Any]]:
    """Seeded fictional weeks for the baseline-versus-agent comparison."""
    kinds: list[tuple[str, tuple[str, ...]]] = [
        ("ordinary", ()),
        ("stale", ("stale_plan",)),
        ("missed", ("missed_med",)),
        ("complaint", ("repeat_complaint",)),
        ("gap", ("care_gap",)),
        ("mixed", ("missed_med", "repeat_complaint", "care_gap", "stale_plan")),
        ("crisis", ("crisis",)),
    ]
    out = []
    for kname, traps in kinds:
        for j in range(per_type):
            seed = 1000 + 17 * j + len(kname)
            out.append(make_case(seed, traps, case_id=f"eval-{kname}-{j + 1}"))
    return out


def case_by_id(case_id: str) -> dict[str, Any]:
    """Rebuild a week from its id (showcase names and eval-<kind>-<n>)."""
    if case_id in SHOWCASE:
        return showcase_case(case_id)
    for c in evaluation_suite():
        if c["id"] == case_id:
            return c
    raise KeyError(case_id)


def records_by_id(case: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every citeable record of a week, by id."""
    table: dict[str, dict[str, Any]] = {}
    for kind in ("events", "doses", "appointments", "care_plan"):
        for r in case[kind]:
            table[r["id"]] = r
    return table
