# Chingu Care AI Care Coordinator

**Every sentence is tied to a record, or it does not leave.**

An agent for the family of an older parent who lives far away. It reads her week, writes each family member a note in their own language, and drafts messages to her clinic and pharmacy. A checker made of plain code, `coordinator/verifier.py`, refuses any sentence a record cannot back, and a person approves every message. The demo is live at https://chingu-care-ai-care-coordinator.vercel.app.

Built by Ebenworks for lablab's Agent Stack 48 (Track 01, Specialized AI Agents; Human+Tech Week, Healthspan and human well-being) in the 48-hour window of 12 to 13 December 2026. It comes from the world of Chingu Care AI, which talks with older parents in Korean or English and tells their children and grandchildren, at home or abroad, how each day went.

**Demo:** https://chingu-care-ai-care-coordinator.vercel.app (replay recorded runs, try to get a bad sentence through, approve a message, break the audit log)

Every person, clinic, pharmacy and record in this repository is invented. Nothing comes from a real user.

## The problem it solves

Kim Sunja, 78, lives in Busan. Her son Daniel is in Toronto and reads English. Her daughter Ji-woo is in Seoul and reads Korean. Each week they hear how she is. One record says *"planted the seedlings in the window boxes"*. A fluent model writes *"seems to be planning to plant the seedlings"*, and a child abroad now believes the wrong thing about their mother's day. The same family needs a visit request to her clinic when a blood-pressure check is overdue, and a question to her pharmacy when a morning tablet is missed on three days.

## How it works

The agent has seven tools: `read_week`, `read_medicine_log`, `read_care_plan`, `submit_note`, `propose_action`, `escalate_to_human` and `finish`. The model chooses which to call. Every rule that matters runs inside the tools, in code:

- **Consent.** `read_week` returns only the categories that family member agreed to hear, and logs what it withheld.
- **The checker.** `submit_note` runs `coordinator/verifier.py`, which has no model in it. A note is refused with reasons unless every statement cites records that exist, carries a claim that fits them, keeps a finished act out of the future tense (English and Korean), makes no guess about what someone did or will do, uses only numbers from the cited records, stays inside what the reader agreed to hear, avoids diagnosis, dosage advice and quoted speech, and is in the reader's language. After three refusals the note is held for a person instead of delivered.
- **A person decides.** `propose_action` checks a message to the clinic, the pharmacy or a family member and queues it as pending. A family member approves, edits (checked again) or declines it. Approval moves it to a simulated outbox. Nothing is sent anywhere.
- **Emergencies.** `escalate_to_human` names 119 or 911 first. While a safety record has no escalation, every routine proposal is refused.
- **An audit log.** Every step is written to an append-only log where each row holds the SHA-256 of the row before it. Change a row and the chain breaks at that row.

[docs/architecture.md](docs/architecture.md) has the diagram and the full rule list.

## Measured

Same model, same invented weeks, same rules, two ways of working. Both are scored by `coordinator/scoring.py`. The one-shot arm gets the whole week in a single prompt with the rules in words, no tools and no checker, and its text counts as delivered as written. The agent arm counts what passed the checker and what entered the approval queue.

| | Weeks with nothing wrong delivered | Weeks with a rule broken in what was delivered |
|---|---|---|
| One prompt, no tools, no checker | 9 of 28 | 15 |
| The Care Coordinator | 28 of 28 | 0 |

4 of the one-shot weeks are in neither column: 2 got no reply from the model service (HTTP 503 after three tries) and 2 left out a message the week needed.

28 invented weeks (4 of each of 7 kinds), Claude Sonnet tier through Njere Engine (Ebenworks' model gateway), temperature 0.4, run 2026-12-12. What the one-shot arm delivered: ungrounded number 15, wrong language 3, claim mismatch 2, speculation 1. The agent's checker refused 40 faults across 18 weeks before anything was delivered. The result file is `eval/results/sonnet-4x7.json`; rerun it with `eval/run_eval.py`.

Separately, with no model: `python3 -m coordinator.mutation` takes passing notes, breaks each in one known way (14 kinds, applied 450 times across 21 weeks) and counts the refusals: 450 of 450. The breakages are ones we wrote, from what the checker is meant to catch.

## Run it

```bash
python3 -m pytest                       # 61 tests, scripted stand-in model, no key
python3 -m coordinator.mutation         # the checker's deterministic test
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
| `coordinator/cases.py` | The invented weeks, built from a seed and a list of situations, so the tests and the site rebuild the same week |
| `recordings/` | Three full agent runs with a live model: tool calls, refusals and repairs |
| `eval/` | The comparison runner and its result files |
| `site/`, `api/` | The demo: static page and one function that runs the same checker |
| `tools/`, `docs/` | Builders, the architecture note, the slides and the cover |

## Scope

The Care Coordinator reads records a family already holds and writes what they say. It never diagnoses, never advises on doses and never quotes the parent. Chingu Care AI is not a medical device and does not replace 119 (911 in the US and Canada).

## Licence

MIT. Copyright 2026 Ebenworks Systems (Private) Limited.
