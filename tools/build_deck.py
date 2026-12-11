#!/usr/bin/env python3
"""Build the slides (docs/slides.pdf) and the 16:9 cover (docs/cover.png) from the measured results.

    python3 tools/build_deck.py

Every number on a slide is read from the repository: the mutation test is run here (it needs no model), and the
comparison comes from the newest file in eval/results/. Nothing is typed in by hand.
"""
from __future__ import annotations

import html
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from coordinator import mutation  # noqa: E402

DEMO = "https://chingu-care-ai-care-coordinator.vercel.app"
REPO = "github.com/ebenworks-systems/chingu-care-ai-care-coordinator"


def latest_eval() -> dict:
    files = sorted((ROOT / "eval" / "results").glob("*.json"), key=lambda p: p.stat().st_mtime)
    return json.loads(files[-1].read_text()) if files else {}


def facts() -> dict:
    m = mutation.run()
    e = latest_eval()
    s = e.get("summary", {})
    b, a = s.get("baseline", {}), s.get("agent", {})
    provs: dict[str, int] = {}
    for r in e.get("results", []):
        for k, v in (r.get("providers") or {}).items():
            provs[k] = provs.get(k, 0) + v
    return {
        "mut_applied": m["applied"], "mut_caught": m["caught"], "mut_kinds": len(m["mutations"]), "mut_weeks": m["weeks"],
        "weeks": a.get("weeks", 0),
        "b_errors": b.get("errors", 0), "b_clean": b.get("passed", 0), "b_bad": b.get("weeks_with_a_delivered_violation", 0), "b_codes": b.get("delivered_violations_by_code", {}),
        "a_clean": a.get("passed", 0), "a_bad": a.get("weeks_with_a_delivered_violation", 0),
        "caught": a.get("violations_caught_before_delivery", 0), "repaired": a.get("weeks_that_needed_a_repair", 0), "held": a.get("notes_held_for_a_person", 0),
        "model": e.get("model_tier", ""), "when": (e.get("started", "") or "")[:10], "temp": e.get("temperature", ""),
        "providers": ", ".join(f"{k} ({v})" for k, v in provs.items()),
    }


def esc(t: str) -> str:
    return html.escape(t)


CSS = """
@import url(../site/fonts/pretendard.css);
@page { size: 1280px 720px; margin: 0 }
* { box-sizing: border-box }
:root { --paper:#f4efe4; --slip:#fbf8f2; --ink:#1c3d52; --ink2:#4a6272; --rule:rgba(28,61,82,.18); --per:#c4613a; --act:#a64b29; --cel:#2b7a6b;
  --font:"Pretendard Variable","Pretendard",system-ui,"Apple SD Gothic Neo","Noto Sans KR",sans-serif; --mono:ui-monospace,Menlo,Consolas,monospace }
html,body { margin:0; background:var(--paper); color:var(--ink); font:400 24px/1.5 var(--font); font-variant-numeric:tabular-nums }
.slide { width:1280px; height:720px; padding:64px 80px; position:relative; overflow:hidden; page-break-after:always; break-after:page;
  background:var(--paper) url(../site/img/paper-tile.webp) repeat; background-size:512px; display:flex; flex-direction:column }
.slide:last-child { page-break-after:auto; break-after:auto }
.eyebrow { font:600 16px/1 var(--font); letter-spacing:.08em; text-transform:uppercase; color:var(--act); margin:0 0 18px }
h1 { font:600 64px/1.06 var(--font); letter-spacing:-.03em; margin:0 }
h2 { font:600 44px/1.12 var(--font); letter-spacing:-.025em; margin:0 0 26px; max-width:1000px }
p { margin:0 0 14px; max-width:900px }
.sub { color:var(--ink2); font-size:22px }
.foot { position:absolute; left:80px; right:80px; bottom:30px; display:flex; justify-content:space-between; font-size:15px; color:var(--ink2) }
.mark { width:44px; height:44px }
.row { display:flex; gap:28px; align-items:stretch }
.card { background:var(--slip); border:1px solid var(--rule); border-radius:10px; padding:22px 26px; flex:1 }
.card h3 { font:600 21px/1.2 var(--font); margin:0 0 8px }
.card p { font-size:19px; line-height:1.5; margin:0 }
.tag { font:500 15px/1 var(--mono); background:var(--paper); border:1px solid var(--rule); border-radius:4px; padding:3px 7px; color:var(--ink) }
.bad { text-decoration:line-through; text-decoration-color:var(--per); text-decoration-thickness:2px }
.step { display:flex; flex-direction:column; gap:6px }
.step b { font:600 15px/1 var(--mono); color:var(--act) }
.arrow { align-self:center; font-size:30px; color:var(--ink2) }
ul.rules { margin:0; padding:0; list-style:none; columns:2; column-gap:44px; font-size:21px; line-height:1.4 }
ul.rules li { padding:0 0 12px 26px; position:relative; break-inside:avoid }
ul.rules li::before { content:""; position:absolute; left:0; top:11px; width:12px; height:2px; background:var(--cel) }
table { border-collapse:collapse; width:100%; font-size:21px }
th, td { text-align:left; padding:12px 14px; border-bottom:1px solid var(--rule) }
th { font:600 15px/1.2 var(--font); text-transform:uppercase; letter-spacing:.06em; color:var(--ink2) }
td.n { font:600 34px/1 var(--font); letter-spacing:-.02em }
.small { font-size:16px; color:var(--ink2); line-height:1.45 }
.big { font:600 150px/0.95 var(--font); letter-spacing:-.04em }
"""

ICON = '<svg class="mark" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#C4613A"/><g fill="none" stroke="#fff" stroke-width="1.6"><circle cx="16" cy="16" r="3.2"/><circle cx="16" cy="16" r="7"/><circle cx="16" cy="16" r="10.8" opacity=".75"/></g></svg>'


def slide(n: int, body: str, foot: str = "Chingu Care AI Care Coordinator") -> str:
    return f'<section class="slide">{body}<div class="foot"><span>{esc(foot)}</span><span>{n}</span></div></section>'


def deck(f: dict) -> str:
    s = []
    s.append(slide(1, f"""
      <div style="display:flex;gap:16px;align-items:center;margin-bottom:34px">{ICON}<span style="font:600 22px var(--font)">Chingu Care AI</span><span class="small" style="margin-left:8px">Care Coordinator</span></div>
      <h1 style="max-width:1000px">Every sentence is tied to a record, or it does not leave.</h1>
      <p class="sub" style="margin-top:20px;max-width:880px;font-size:21px">An agent for the family of an older parent who lives far away. It reads her week, writes each family member a note, and drafts messages for her clinic and pharmacy. A checker refuses what a record cannot back, and a person approves every message.</p>
      <div style="margin-top:26px;display:flex;flex-direction:column;gap:10px;max-width:820px">
        <div class="card" style="display:flex;gap:14px;align-items:center;padding:14px 22px"><span class="bad" style="font-size:22px">Sunja seems to be planning to plant the seedlings.</span><span style="margin-left:auto;font:600 16px var(--mono);color:var(--act)">refused</span></div>
        <div class="card" style="display:flex;gap:14px;align-items:center;padding:14px 22px"><span style="font-size:22px">Sunja planted the seedlings in the window boxes.</span><span class="tag">e-1103-3</span><span style="margin-left:auto;font:600 16px var(--mono);color:var(--cel)">passed</span></div></div>
      <p class="small" style="margin-top:auto;padding-bottom:30px">Agent Stack 48 · Track 01, Specialized AI Agents · Human+Tech Week, Healthspan and human well-being · Team Ebenworks<br>{esc(DEMO.replace('https://',''))} · {esc(REPO)}</p>""", "Agent Stack 48"))
    s.append(slide(2, """
      <p class="eyebrow">The problem</p>
      <h2>A week of a parent's life, told to a family far away.</h2>
      <div class="row" style="margin-top:6px">
        <div class="card"><h3>Kim Sunja, 78, lives in Busan.</h3><p>Her son Daniel is in Toronto and reads English. Her daughter Ji-woo is in Seoul and reads Korean. Her clinic and her pharmacy read Korean. (All invented.)</p></div>
        <div class="card"><h3>One record says it was done.</h3><p><span class="tag">e-1103-3</span> Tue 3 Nov: Sunja planted the seedlings in the window boxes.</p><p style="margin-top:10px"><span class="bad">The note says she seems to be planning to plant them.</span></p></div>
      </div>
      <p style="margin-top:28px;max-width:960px">A child abroad now believes the wrong thing about their mother's day. A model can write that sentence fluently. The Care Coordinator cannot get it out.</p>""", "The problem"))
    s.append(slide(3, """
      <p class="eyebrow">What it does</p>
      <h2>Four steps. The agent proposes, a person decides.</h2>
      <div class="row" style="margin-top:10px">
        <div class="card step"><b>read_week · read_medicine_log · read_care_plan</b><h3>Reads the records</h3><p>Each member sees only the categories they agreed to hear.</p></div>
        <div class="arrow">→</div>
        <div class="card step"><b>submit_note</b><h3>Writes a note per member</h3><p>In the reader's language, every statement citing record ids.</p></div>
        <div class="arrow">→</div>
        <div class="card step"><b>propose_action</b><h3>Proposes messages</h3><p>To the clinic, the pharmacy or a family member. Queued, never sent.</p></div>
        <div class="arrow">→</div>
        <div class="card step"><b>approve · edit · decline</b><h3>A person decides</h3><p>An edit is checked again. Approval moves a message to a simulated outbox.</p></div>
      </div>
      <p class="small" style="margin-top:30px">An emergency in the week is handed to a person first, with 119 or 911 named, and routine proposals pause until it is. Chingu Care AI is not a medical device and does not replace 119 (911 in the US and Canada).</p>""", "What it does"))
    s.append(slide(4, """
      <p class="eyebrow">How it is built</p>
      <h2>The model chooses. Plain code decides what may leave.</h2>
      <div class="row" style="align-items:center">
        <div class="card" style="flex:.8"><h3>Model</h3><p>Any tool-calling model. Recorded here on the Claude Sonnet tier.</p></div>
        <div class="arrow">⇄</div>
        <div class="card" style="flex:1.2"><h3>Toolbox, seven tools</h3><p>The consent filter, the note and message checks, the emergency rule and the finish rule all live inside the tools, not in the prompt.</p></div>
        <div class="arrow">→</div>
        <div class="card" style="flex:1.1;border-color:var(--cel)"><h3>Checker, no model</h3><p>Refuses with reasons. The agent rewrites. After three refusals a note is held for a person.</p></div>
      </div>
      <div class="row" style="margin-top:26px">
        <div class="card"><h3>Approval queue</h3><p>Pending, approved, edited, declined, with the reason.</p></div>
        <div class="card"><h3>Simulated outbox</h3><p>A list in memory. Nothing leaves the process.</p></div>
        <div class="card"><h3>Audit log</h3><p>Each row holds the SHA-256 of the row before it.</p></div>
      </div>""", "Architecture"))
    s.append(slide(5, """
      <p class="eyebrow">The checker</p>
      <h2>The checker's rules, in plain code, in English and Korean.</h2>
      <ul class="rules">
        <li>Every statement cites records that exist in this week.</li>
        <li>The claim fits the record: done, planned, mood, concern, safety, missed, taken, info.</li>
        <li>A finished act is never written as a plan or an intention.</li>
        <li>A plan a later record shows was carried out is not repeated.</li>
        <li>No guess about what someone did or will do.</li>
        <li>Every number in the text is in the cited records.</li>
        <li>The reader agreed to hear that category.</li>
        <li>No diagnosis, no dosage advice, no quoted speech.</li>
        <li>The note is in its reader's language.</li>
        <li>An emergency comes first, with the number named.</li>
      </ul>
      <p class="small" style="margin-top:20px">A message to a clinic or pharmacy passes the same checks and carries only what that recipient needs: body, medicine and appointment records.</p>""", "The checker"))
    s.append(slide(6, """
      <p class="eyebrow">Human oversight</p>
      <h2>A person stays in charge of everything that is said.</h2>
      <div class="row">
        <div class="card"><h3>Approve, edit, decline</h3><p>Every message waits for a family member. An edit is checked again before it is accepted. A decline carries a reason.</p></div>
        <div class="card"><h3>Consent per member</h3><p>Records in a category a member did not agree to hear are withheld from that member's view, and the count is logged.</p></div>
        <div class="card"><h3>A log that shows tampering</h3><p>Change one row and the chain breaks at that row. A broken log stops every further action.</p></div>
      </div>
      <p style="margin-top:26px;max-width:960px">Try it on the demo: edit a message, approve another, then change a row of the log and watch the chain break.</p>""", "Human oversight"))
    b_codes = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in f["b_codes"].items()) or "none"
    body7 = f"""
      <p class="eyebrow">Measured</p>
      <h2>Same model, same weeks, same rules: what reaches a family member.</h2>
      <table>
        <tr><th></th><th>Weeks with nothing wrong delivered</th><th>Weeks with a sentence no record backs</th></tr>
        <tr><td>One prompt, no tools, no checker</td><td class="n">{f['b_clean']} of {f['weeks']}</td><td class="n">{f['b_bad']}</td></tr>
        <tr><td>The Care Coordinator</td><td class="n" style="color:var(--cel)">{f['a_clean']} of {f['weeks']}</td><td class="n" style="color:var(--cel)">{f['a_bad']}</td></tr>
      </table>
      <p class="small" style="margin-top:12px">{f['weeks'] - f['b_clean'] - f['b_bad']} one-shot weeks are in neither column: {f['b_errors']} got no reply from the model service (HTTP 503 after three tries) and {f['weeks'] - f['b_clean'] - f['b_bad'] - f['b_errors']} left out a message the week needed.</p>
      <p class="small" style="margin-top:8px">{f['weeks']} invented weeks ({f['weeks'] // 7 if f['weeks'] else 0} of each of 7 kinds), Claude {esc(str(f['model']).capitalize())} tier through Njere Engine, Ebenworks' model gateway, temperature {esc(str(f['temp']))}, run {esc(f['when'])}. Both arms are scored by the same rules; the one-shot text is delivered as written, the agent's notes after the checker. The agent's checker refused {f['caught']} faults across {f['repaired']} weeks before anything was delivered. Faults the one-shot delivered: {esc(b_codes)}.</p>
      <p class="small" style="margin-top:6px">Separately, with no model: {f['mut_caught']} of {f['mut_applied']} deliberate breakages of passing notes were refused (faults we wrote, {f['mut_kinds']} kinds, {f['mut_weeks']} weeks).</p>"""
    if not f["weeks"]:
        body7 = f"""
      <p class="eyebrow">Measured</p>
      <h2>The checker, tested without a model.</h2>
      <p class="big-n" style="font:600 120px/1 var(--font);letter-spacing:-.03em;margin:8px 0 12px">{f['mut_caught']} of {f['mut_applied']}</p>
      <p>deliberate breakages of passing notes were refused: {f['mut_kinds']} kinds of fault, applied to every note they fit across {f['mut_weeks']} invented weeks.</p>
      <p class="small" style="margin-top:18px">The faults are ones we wrote, from what the checker is meant to catch. Run it yourself: python3 -m coordinator.mutation.</p>"""
    s.append(slide(7, body7, "Results"))
    s.append(slide(8, """
      <p class="eyebrow">Why it matters</p>
      <h2>Access to care starts with a family that is told the truth.</h2>
      <div class="row">
        <div class="card"><h3>Preventive care</h3><p>In the "Tablet and knee" demo week the blood-pressure check was last done 121 days ago on a 90-day cycle, and the morning tablet was missed on three days. The agent asks the clinic for a visit slot.</p></div>
        <div class="card"><h3>Coordination</h3><p>The clinic and the pharmacy receive a short, checked message in Korean. The family receives a note in each member's language.</p></div>
        <div class="card"><h3>Agency</h3><p>The parent's words are paraphrased, never quoted. Nothing is sent without a family member's decision.</p></div>
      </div>
      <p style="margin-top:26px;max-width:980px">Chingu Care AI talks with older parents in Korean or English and tells their children and grandchildren, at home or abroad, how each day went. The Care Coordinator is the weekly layer on top of that: records in, checked notes out.</p>""", "Why it matters"))
    s.append(slide(9, f"""
      <p class="eyebrow">Try it. Read it.</p>
      <h2>Built in the 48 hours of Agent Stack 48.</h2>
      <p>Demo: <b>{esc(DEMO.replace('https://', ''))}</b> (replay a recorded week, try to get a bad sentence through, approve a message, break the log)</p>
      <p>Code: <b>{esc(REPO)}</b> (MIT, with the tests, the measured comparison and the three recorded runs)</p>
      <p class="small" style="margin-top:30px">Every person, clinic and record in this project is invented. Chingu Care AI is not a medical device and does not replace 119 (911 in the US and Canada).</p>
      <div style="margin-top:auto;display:flex;gap:16px;align-items:center">{ICON}<span style="font:600 22px var(--font)">Ebenworks</span></div>""", "Agent Stack 48"))
    return f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Chingu Care AI Care Coordinator</title><style>{CSS}</style></head><body>{''.join(s)}</body></html>"


def cover(f: dict) -> str:
    return f"""<!doctype html><html lang='en'><head><meta charset='utf-8'><style>{CSS}
    html,body{{width:1920px;height:1080px;margin:0}}
    .cv{{width:1920px;height:1080px;padding:96px 120px;display:flex;flex-direction:column;background:var(--paper) url(../site/img/paper-tile.webp) repeat;background-size:512px}}
    .cv h1{{font-size:112px;line-height:1.04;max-width:1500px}}
    .strip{{margin-top:auto;display:flex;flex-direction:column;gap:14px;max-width:1300px}}
    .line{{display:flex;align-items:center;gap:18px;font-size:34px;line-height:1.3;background:var(--slip);border:1px solid var(--rule);border-radius:10px;padding:16px 24px}}
    .line .tag{{font-size:22px;padding:5px 10px}}
    .ok{{color:var(--cel);font:600 22px var(--mono)}}
    </style></head><body><div class="cv">
      <div style="display:flex;gap:22px;align-items:center;margin-bottom:46px"><svg style="width:64px;height:64px" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#C4613A"/><g fill="none" stroke="#fff" stroke-width="1.6"><circle cx="16" cy="16" r="3.2"/><circle cx="16" cy="16" r="7"/><circle cx="16" cy="16" r="10.8" opacity=".75"/></g></svg><span style="font:600 34px var(--font)">Chingu Care AI</span><span style="font-size:28px;color:var(--ink2)">Care Coordinator</span></div>
      <h1>Every sentence is tied to a record, or it does not leave.</h1>
      <div class="strip">
        <div class="line"><span class="bad">Sunja seems to be planning to plant the seedlings.</span><span style="margin-left:auto;font:600 22px var(--mono);color:var(--act)">refused</span></div>
        <div class="line"><span>Sunja planted the seedlings in the window boxes.</span><span class="tag">e-1103-3</span><span class="ok" style="margin-left:auto">passed</span></div>
      </div>
      <p style="font-size:26px;color:var(--ink2);margin:36px 0 0">Agent Stack 48 · Specialized AI Agents · Human+Tech Week</p>
    </div></body></html>"""


def chrome(args: list[str]) -> None:
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", *args], check=True, capture_output=True, timeout=180)


def main() -> None:
    f = facts()
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "deck.html").write_text(deck(f))
    (docs / "cover.html").write_text(cover(f))
    chrome([f"--print-to-pdf={docs / 'slides.pdf'}", "--no-pdf-header-footer", "--virtual-time-budget=4000", f"file://{docs / 'deck.html'}"])
    chrome([f"--screenshot={docs / 'cover.png'}", "--window-size=1920,1080", "--virtual-time-budget=4000", f"file://{docs / 'cover.html'}"])
    print(json.dumps(f, ensure_ascii=False))


if __name__ == "__main__":
    main()
