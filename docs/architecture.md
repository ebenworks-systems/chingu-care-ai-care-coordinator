# Architecture

The Care Coordinator is a tool-calling agent with a deterministic checker between the model and every person. The model chooses what to do next. Plain code decides what may leave.

```mermaid
flowchart LR
    W[A week of records<br/>medicine log, call notes,<br/>care plan, emergency flags] --> T
    subgraph Agent loop
        M[Model] -- tool call --> T[Toolbox]
        T -- result or refusal --> M
    end
    T --> V{Checker<br/>plain code}
    V -- refused, with reasons --> M
    V -- passed --> N[Family notes<br/>one per member]
    T --> Q[Approval queue]
    Q --> P[A family member<br/>approves, edits or declines]
    P --> O[Simulated outbox]
    T --> A[(Hash-chained audit log)]
    Q --> A
    P --> A
```

## The tools

The agent has seven tools. Every rule that matters is enforced inside them, not in the prompt.

| Tool | What it does | What the code enforces |
|---|---|---|
| `read_week(member)` | Returns the week's records as that family member may see them. | Records in a category the member did not agree to hear are withheld, and the count withheld is logged. |
| `read_medicine_log(member)` | Doses taken and missed. | Same consent filter. |
| `read_care_plan(member)` | Checks and appointments the clinic set. | Same consent filter. |
| `submit_note(member, language, statements)` | Offers a family note. Each statement carries its text, a claim label and the ids of the records behind it. | The checker runs inside the tool. A note with any violation is refused with the reasons. After three refusals the note is held for a person instead of delivered. |
| `propose_action(kind, to, body, evidence)` | Proposes a message to the clinic, the pharmacy or a family member. | The message is checked, then queued as pending. Nothing is sent. |
| `escalate_to_human(reason, evidence)` | Hands an emergency to a person. | Must cite a safety record. The alert names 119 or 911 first. While a safety record has no escalation, and while an emergency is open, every routine proposal is refused. |
| `finish` | Ends the run. | Refused while a family member has neither a passed note nor a note held for a person, or while a safety record has no escalation. |

## The checker

`coordinator/verifier.py` contains no model. For a note, each statement is checked against the records it cites:

- It cites at least one record, and every id exists in this week.
- Its claim label (`done`, `planned`, `mood`, `concern`, `safety`, `missed`, `taken`, `info`) fits the kind of record behind it.
- A finished act is not written as a plan or an intention, in English or in Korean. A plan that a later record shows was carried out is not repeated as a plan.
- No guess about what someone did, is doing or will do (`may be`, `seems`, `probably`, `것 같`, `아마`): a sentence states a record or asks a question.
- Every number in the text exists in the cited records.
- The reader agreed to hear that category.
- No diagnosis, no dosage advice, no quoted speech.
- The text is in the reader's language.
- If the week holds an emergency, the first statement is the emergency and names the number.

A message to a clinic or a pharmacy goes through the same checks, plus minimum-necessary: a clinic or pharmacy receives only body, medicine or appointment records.

## Human oversight

`coordinator/oversight.py` holds the approval queue, the outbox and the audit log.

- A family member approves, edits or declines each message. An edit is checked again before it is accepted. A decline carries a reason.
- Approving moves the message to a simulated outbox, a list in memory. Nothing leaves the process.
- Every step is written to an append-only log. Each entry carries the SHA-256 of the one before it, so changing or removing an entry breaks the chain at that entry. The demo lets you change a row and see where the chain breaks, and a broken log stops every further action.

## The measurements

- `python3 -m coordinator.mutation` takes notes that pass, breaks each in one known way, and counts how many breakages the checker refuses. It needs no model.
- `eval/run_eval.py` gives one model the same fictional weeks twice: once as a single prompt with the same rules in words and no tools (the baseline), once through the agent. Both arms are scored by `coordinator/scoring.py` against the same rules. What counts as delivered is the only difference: the baseline's text as written, the agent's notes after the checker and its messages once queued.
- `tools/record.py` records full agent runs on three showcase weeks, which the demo replays step by step. Each recording carries its date, the model tier and the provider that answered each call.

## Where the model comes from

`coordinator/llm.py` speaks the OpenAI chat-completions shape with tool calls, so it works with any compatible endpoint. The recordings and the measured run in this repository were made through Njere Engine, Ebenworks' own model gateway, with the Claude Sonnet tier. The address and key are read from the environment and are never in the code. The tests use a scripted stand-in model (`coordinator/standin.py`) and need no key.

## The demo site

`site/` is static HTML, CSS and one script, with the Pretendard variable font served from the site itself. `api/check.py` is one small function that runs the same checker on a sentence a visitor types, a queue action, or a log a visitor changed. The server keeps nothing between requests: the page holds the queue and the audit log and sends them with each request. No model is called and nothing is sent anywhere.
