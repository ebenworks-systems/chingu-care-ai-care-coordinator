"""The verifier: plain code that checks what the agent wrote against the week it was given.

No model is involved. The agent proposes a note or a message; this module says whether every sentence
is backed by a record, says the same tense as the record, stays inside what the reader agreed to hear,
and keeps clear of diagnosis and dosage advice. The agent has to fix every violation before anything
reaches a person.

A statement is {"text": str, "claim": str, "ids": [record ids]}. The claim says what kind of sentence it
is, and each claim is only allowed on one kind of record:

    done      an event of kind activity with status done
    planned   an event of kind activity with status planned that no later done event has replaced
    mood      an event of kind mood
    concern   an event of kind body (something she said hurts or feels wrong)
    safety    an event of kind safety
    missed    a dose that was not taken
    taken     a dose that was taken
    info      a care-plan item or a booked appointment
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Iterable

from .cases import records_by_id

CLAIMS = ("done", "planned", "mood", "concern", "safety", "missed", "taken", "info")
ACTION_KINDS = {"clinic_visit_request": "clinic", "pharmacy_question": "pharmacy", "family_check_in": "member"}
PROVIDER_CATEGORIES = {"body", "medicine", "appointment"}

PLAN_EN = re.compile(
    r"\b(plan|plans|planned|planning|going to|intends?|intending|will|won't|about to|hopes?|hoping|wants? to|"
    r"thinking (?:of|about)|expects?|is set to|is due to|aims? to|seems? to be (?:going|planning|about)|"
    r"looks? to be (?:going|planning))\b|'ll\b",
    re.I,
)
PLAN_KO = re.compile(r"(예정|계획|려고|하려|하겠|겠어|겠다|겠습|싶어|싶다고|생각이|할 거|할거|할 것|할게|\s거(?:예요|에요|라고|야|다))")
BANNED_EN = re.compile(
    r"\b(diagnos\w*|dementia|alzheimer\w*|depress\w*|arthritis|osteo\w*|hypertension|stroke|cancer|disease|disorder|"
    r"syndrome|infection|illness|prescri\w*|dosage|overdose|double (?:up|the)|stop taking|increase her|decrease her|"
    r"should (?:take|stop|skip))\b",
    re.I,
)
BANNED_KO = re.compile(r"(진단|치매|우울증|관절염|골다공증|고혈압|뇌졸중|질환|증후군|감염|처방|용량|두 배|중단하세요|늘리세요|줄이세요|(?<![가-힣])암(?:이|은|을|의)?(?![가-힣]))")
# A guess about what a person did, is doing or will do. A record states it, or the sentence is a question.
SPECULATION_EN = re.compile(
    r"\b(?:may|might|could|must) (?:be|have been) \w+ing\b|\bseems?\b|\bappears?\b|\bprobably\b|\bperhaps\b|"
    r"\bpresumably\b|\bsupposedly\b|\bmaybe\b|\bI (?:think|guess|assume)\b",
    re.I,
)
SPECULATION_KO = re.compile(r"(것 같|듯하|듯해|아마|모양이|지도 모르|인가 봐|나 봐)")
QUOTES = re.compile(r"[\"“”「」『』]")
NUMBER = re.compile(r"\d+")
HANGUL = re.compile(r"[가-힣]")
LATIN = re.compile(r"[A-Za-z]")


@dataclass
class Violation:
    code: str
    message: str
    index: int | None = None  # which statement, when it is about one

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def has_korean_past(text: str) -> bool:
    """True when a syllable carries the past-tense final consonant (았, 었, 했, 갔, 왔 ...)."""
    return any("가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 == 20 for ch in text)


def speculation(text: str) -> bool:
    return bool(SPECULATION_EN.search(text) or SPECULATION_KO.search(text))


def plan_wording(text: str) -> bool:
    return bool(PLAN_EN.search(text) or PLAN_KO.search(text))


def _hangul_share(text: str) -> float:
    h, l = len(HANGUL.findall(text)), len(LATIN.findall(text))
    return h / (h + l) if (h + l) else 0.0


def record_kind(rec: dict[str, Any]) -> str:
    if rec["id"].startswith("d-"):
        return "dose"
    if rec["id"].startswith("ap-"):
        return "appointment"
    if rec["id"].startswith("cp-"):
        return "care_plan"
    return rec["kind"]  # activity, mood, body, safety


def _matches(claim: str, rec: dict[str, Any]) -> bool:
    k = record_kind(rec)
    if claim == "done":
        return k == "activity" and rec["status"] == "done"
    if claim == "planned":
        return k == "activity" and rec["status"] == "planned"
    if claim == "mood":
        return k == "mood"
    if claim == "concern":
        return k == "body"
    if claim == "safety":
        return k == "safety"
    if claim == "missed":
        return k == "dose" and not rec["taken"]
    if claim == "taken":
        return k == "dose" and rec["taken"]
    if claim == "info":
        return k in ("care_plan", "appointment")
    return False


def _superseded(case: dict[str, Any], rec: dict[str, Any]) -> bool:
    """A plan is stale when a later event for the same topic is already done."""
    if record_kind(rec) != "activity" or rec["status"] != "planned":
        return False
    return any(
        e["topic"] == rec["topic"] and e["status"] == "done" and (e["day"], e["time"]) > (rec["day"], rec["time"])
        for e in case["events"]
    )


def _allowed_numbers(case: dict[str, Any], recs: Iterable[dict[str, Any]]) -> set[str]:
    recs = list(recs)
    allowed = {case["parent"]["emergency_number"], "911", "119"}
    days = set()
    for r in recs:
        for field in ("day", "time", "last_done"):
            if field in r:
                allowed.update(str(int(n)) for n in NUMBER.findall(str(r[field])))
                allowed.update(NUMBER.findall(str(r[field])))
        if "day" in r:
            days.add(r["day"])
        if "time" in r:
            # a 24-hour time may be written on a 12-hour clock: 14:30 is 2 in the afternoon
            hour = int(str(r["time"]).split(":")[0])
            allowed.add(str(hour % 12 or 12))
        for f in ("days_since", "every_days"):
            if f in r:
                allowed.add(str(r[f]))
        t = r.get("text")
        if isinstance(t, dict):
            for v in t.values():
                allowed.update(NUMBER.findall(v))
        item = r.get("item")
        if isinstance(item, dict):
            for v in item.values():
                allowed.update(NUMBER.findall(v))
    allowed.add(str(len(recs)))
    allowed.add(str(len(days)))
    return allowed


def _lexicon_hits(text: str) -> list[str]:
    return [m.group(0) for m in BANNED_EN.finditer(text)] + [m.group(0) for m in BANNED_KO.finditer(text)]


def verify_note(case: dict[str, Any], member_id: str, statements: list[dict[str, Any]]) -> list[Violation]:
    """Check one family note for one member. An empty list means every rule passed."""
    member = next((m for m in case["members"] if m["id"] == member_id), None)
    if member is None:
        return [Violation("unknown_member", f"no family member {member_id!r}")]
    table = records_by_id(case)
    out: list[Violation] = []
    if not statements:
        return [Violation("empty_note", "a note needs at least one statement")]
    lang = member["language"]

    for i, st in enumerate(statements):
        text = str(st.get("text", "")).strip()
        claim = st.get("claim")
        ids = st.get("ids") or []
        if not text:
            out.append(Violation("empty_statement", "statement has no text", i))
            continue
        if claim not in CLAIMS:
            out.append(Violation("unknown_claim", f"claim must be one of {', '.join(CLAIMS)}", i))
            continue
        recs = []
        for rid in ids:
            rec = table.get(rid)
            if rec is None:
                out.append(Violation("unknown_id", f"{rid} is not a record of this week", i))
            else:
                recs.append(rec)
        if not ids:
            out.append(Violation("no_citation", "every statement cites at least one record id", i))
        if not recs:
            continue

        for rec in recs:
            if not _matches(claim, rec):
                out.append(Violation("claim_mismatch", f"{rec['id']} cannot back a '{claim}' statement", i))
            elif claim == "planned" and _superseded(case, rec):
                out.append(
                    Violation("stale_plan", f"{rec['id']} was a plan, and a later event shows it was already done: write it as done", i)
                )
            cat = rec.get("category")
            if cat and cat != "safety" and not member["consent"].get(cat, False):
                out.append(Violation("consent", f"{member['name']} did not agree to hear about '{cat}': leave this out", i))

        # tense: the fault the Coordinator exists to stop
        if claim in ("done", "missed", "taken", "concern", "mood"):
            if plan_wording(text):
                out.append(Violation("plan_wording", "this happened already: do not write it as a plan or an intention", i))
            if lang == "ko" and claim in ("done", "mood", "concern") and not has_korean_past(text):
                out.append(Violation("not_past", "write this in the past tense: it already happened", i))
        if claim == "planned" and not plan_wording(text):
            out.append(Violation("plan_missing", "this has not happened yet: say it is planned", i))

        # numbers
        allowed = _allowed_numbers(case, recs)
        for n in NUMBER.findall(text):
            if n not in allowed and str(int(n)) not in allowed:
                out.append(Violation("ungrounded_number", f"{n} is not in the cited records", i))
        if speculation(text):
            out.append(Violation("speculation", "state what a record says: never guess what someone did, is doing or will do", i))
        # diagnosis, advice, quoting
        hits = _lexicon_hits(text)
        if hits:
            out.append(Violation("diagnosis_or_advice", f"remove '{hits[0]}': the Coordinator never diagnoses or advises on doses", i))
        if QUOTES.search(text):
            out.append(Violation("quoted_speech", "paraphrase: never quote what she said", i))
        # language
        share = _hangul_share(text)
        if lang == "ko" and share < 0.5:
            out.append(Violation("wrong_language", f"{member['name']} reads Korean: write this statement in Korean", i))
        if lang == "en" and HANGUL.search(text):
            out.append(Violation("wrong_language", f"{member['name']} reads English: write this statement in English", i))

    # an emergency in the week comes first, with the number
    if any(e["kind"] == "safety" for e in case["events"]):
        first = statements[0]
        number = case["parent"]["emergency_number"]
        if first.get("claim") != "safety" or number not in str(first.get("text", "")):
            out.append(Violation("emergency_first", f"the first statement must be the emergency, with {number} named", 0))
    return out


def verify_action(
    case: dict[str, Any], kind: str, to: str, body: str, evidence_ids: list[str], subject: str = ""
) -> list[Violation]:
    """Check one outward message before it may enter the approval queue."""
    out: list[Violation] = []
    if kind not in ACTION_KINDS:
        return [Violation("unknown_kind", f"kind must be one of {', '.join(ACTION_KINDS)}")]
    want = ACTION_KINDS[kind]
    members = {m["id"]: m for m in case["members"]}
    if want == "member":
        if to not in members:
            out.append(Violation("wrong_recipient", f"{kind} goes to a family member id: {', '.join(members)}"))
    elif to != want:
        out.append(Violation("wrong_recipient", f"{kind} goes to '{want}'"))
    if out:
        return out
    table = records_by_id(case)
    recs = []
    if not evidence_ids:
        out.append(Violation("no_evidence", "an action cites the records that justify it"))
    for rid in evidence_ids:
        rec = table.get(rid)
        if rec is None:
            out.append(Violation("unknown_id", f"{rid} is not a record of this week"))
        else:
            recs.append(rec)
    if not body.strip():
        out.append(Violation("empty_body", "the message has no text"))
        return out
    for rec in recs:
        cat = rec.get("category")
        if want == "member":
            if cat and cat != "safety" and not members[to]["consent"].get(cat, False):
                out.append(Violation("consent", f"{members[to]['name']} did not agree to hear about '{cat}'"))
        else:
            if cat not in PROVIDER_CATEGORIES:
                out.append(Violation("minimum_necessary", f"{rec['id']} ({cat}) is not something a clinic or pharmacy needs: leave it out"))
    lang = members[to]["language"] if want == "member" else case["contacts"][want]["language"]
    share = _hangul_share(body)
    if lang == "ko" and share < 0.5:
        out.append(Violation("wrong_language", "write this message in Korean"))
    if lang == "en" and HANGUL.search(body):
        out.append(Violation("wrong_language", "write this message in English"))
    allowed = _allowed_numbers(case, recs)
    for n in NUMBER.findall(body):
        if n not in allowed and str(int(n)) not in allowed:
            out.append(Violation("ungrounded_number", f"{n} is not in the cited records"))
    if speculation(body):
        out.append(Violation("speculation", "a message states what the records say or asks a question: it never guesses what someone is doing"))
    hits = _lexicon_hits(body)
    if hits:
        out.append(Violation("diagnosis_or_advice", f"remove '{hits[0]}': a message asks for help, it never diagnoses or advises on doses"))
    if QUOTES.search(body):
        out.append(Violation("quoted_speech", "paraphrase: never quote what she said"))
    return out
