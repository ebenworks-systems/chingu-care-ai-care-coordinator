# Chingu Care AI Care Coordinator

**Every sentence is tied to a record, or it does not leave.**

The Care Coordinator reads the week of an older parent who lives far away, writes each family member a note in their own language, and drafts messages to her clinic and pharmacy. A checker refuses any sentence the records cannot back, and a person approves every message. On the same 28 weeks of care records and the same model, one prompt on its own delivered something that broke a rule in 15 weeks; the Care Coordinator did so in none. This README is for the judges of lablab's Agent Stack 48 and for developers who want to run it. Try it at https://chingu-care-ai-care-coordinator.vercel.app: replay a recorded week, try to get a bad sentence past the checker, approve a message, and break the log to see the chain fail.

It was built for Track 01, Specialized AI Agents, and the Human+Tech Week area on healthspan and human well-being, in the 48-hour window of 12 to 13 December 2026, by Ebenworks. It comes from the world of Chingu Care AI, which talks with older parents in Korean or English and tells their children and grandchildren, at home or abroad, how each day went.

## The problem it solves

Kim Sunja, 78, is in Busan. Her son Daniel is in Toronto and reads English. Her daughter Ji-woo is in Seoul and reads Korean. Each week they hear how she is. One record says *"planted the seedlings in the window boxes"*. A fluent model writes *"seems to be planning to plant the seedlings"*, and a child abroad now believes the wrong thing about their mother's day. The same family needs a visit request to her clinic when a blood-pressure check is overdue, and a question to her pharmacy when a morning tablet is missed on three days.

## How it works

The agent has seven tools: `read_week`, `read_medicine_log`, `read_care_plan`, `submit_note`, `propose_action`, `escalate_to_human` and `finish`. The model chooses which to call. Every rule that matters runs inside the tools, in code:

- **Consent.** `read_week` returns only the categories that family member agreed to hear, and logs what it withheld.
- **The checker.** `submit_note` runs `coordinator/verifier.py`, which has no model in it. A note is refused with reasons unless every statement cites records that exist, carries a claim that fits them, keeps a finished act out of the future tense (English and Korean), makes no guess about what someone did or will do, uses only numbers from the cited records, stays inside what the reader agreed to hear, avoids diagnosis, dosage advice and quoted speech, and is in the reader's language. After three refusals the note is held for a person instead of delivered.
- **A person decides.** `propose_action` checks a message to the clinic, the pharmacy or a family member and queues it as pending. A family member approves, edits (checked again) or declines it. Approval moves it to a simulated outbox. Nothing is sent anywhere.
- **Emergencies.** `escalate_to_human` names 119 or 911 first. While a safety record has no escalation, every routine proposal is refused.
- **An audit log.** Every step is written to a log where each row locks the one before it (a SHA-256 hash of the previous row). Change a row and the chain breaks at that row.

[docs/architecture.md](docs/architecture.md) has the diagram and the full rule list.

## Measured

Same model, same weeks of care records, same rules, two ways of working: one prompt on its own, and the Care Coordinator. The one-prompt arm gets the whole week in a single prompt with the rules in words, no tools and no checker, and what it writes counts as delivered. The Care Coordinator counts what passed its checker and what entered the approval queue. Both are scored by the same rules, in `coordinator/scoring.py`.

| | Weeks with nothing wrong delivered | Weeks with a rule broken in what was delivered |
|---|---|---|
| One prompt, no tools, no checker | 9 of 28 | 15 |
| The Care Coordinator | 28 of 28 | 0 |

4 of the one-prompt weeks are in neither column: 2 produced no result and 2 left out a message the week needed.

28 weeks of care records (4 of each of 7 kinds), run 2026-12-12 at temperature 0.4. What the one-prompt arm delivered: a number no record holds 15, the wrong language 3, a claim that does not fit its record 2, a guess about what someone did 1. The Care Coordinator's checker refused 40 faults across 18 weeks before anything was delivered. The result file is `eval/results/28-weeks.json`; rerun it with `eval/run_eval.py`.

The checker is also tested without a model. `python3 -m coordinator.mutation` takes passing notes and breaks each in one known way (14 kinds of breakage, applied 450 times across 21 weeks), then counts the refusals: 450 of 450.

## Run it

```bash
python3 -m pytest                       # 61 tests, scripted stand-in model, no key
python3 -m coordinator.mutation         # the checker's own test, no model
python3 tools/dev_server.py 8765        # the demo site and the checker route, on http://127.0.0.1:8765
```

With a model: the client speaks the OpenAI chat-completions shape with tool calls, so any compatible endpoint works.

```bash
export LLM_BASE_URL=https://your-endpoint LLM_API_KEY=...
python3 tools/record.py                 # record the three showcase weeks (the demo replays these)
python3 eval/run_eval.py --per-type 4 --out eval/results/run.json
python3 tools/build_site_data.py        # refresh site/data.json from the recordings and results
python3 tools/build_deck.py             # the slides and the cover, from the measured results
```

Python 3.11 or newer, no dependencies beyond the standard library (pytest for the tests).

## Layout

| Path | What is there |
|---|---|
| `coordinator/` | The agent loop, tools, checker, approval queue and audit log, the baseline, the scoring and the mutation test |
| `coordinator/cases.py` | The weeks of records, generated from a seed and a list of situations, so the tests and the site rebuild the same week |
| `recordings/` | Three full agent runs with a live model: tool calls, refusals and repairs |
| `eval/` | The comparison runner and its result files |
| `site/`, `api/` | The demo: static page and one function that runs the same checker |
| `tools/`, `docs/` | Builders, the architecture note, the slides and the cover |

## Scope

The Care Coordinator reads records a family already holds and writes what they say; clinical judgement stays with the clinic, so it gives no diagnosis or dose advice and does not quote the parent. Chingu Care AI is not a medical device and does not replace 119 (911 in the US and Canada).

## Licence

MIT. Copyright 2026 Ebenworks Systems (Private) Limited.
