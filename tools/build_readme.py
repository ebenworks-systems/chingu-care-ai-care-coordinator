"""Write README.md from tools/readme.template.md and the measured results.

Every number in the README comes from `coordinator.mutation`, the newest file in eval/results and the test collection,
so the README cannot drift from what the code measures:  python3 tools/build_readme.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from build_deck import facts, latest_eval  # noqa: E402


def comparison(f: dict, e: dict) -> str:
    if not f["weeks"]:
        return ("`eval/run_eval.py` gives one model the same invented weeks twice: once as a single prompt with the rules in words, no tools and no checker, "
                "and once through the agent. Both are scored by `coordinator/scoring.py`. Run it with your own endpoint and key; the result file it writes is what the demo and the slides read.")
    codes = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in f["b_codes"].items()) or "nothing"
    file_ = sorted((ROOT / "eval" / "results").glob("*.json"), key=lambda p: p.stat().st_mtime)[-1].name
    return (
        "Same model, same invented weeks, same rules, two ways of working. Both are scored by `coordinator/scoring.py`. The one-shot arm gets the whole week in a single prompt "
        "with the rules in words, no tools and no checker, and its text counts as delivered as written. The agent arm counts what passed the checker and what entered the approval queue.\n\n"
        "| | Weeks with nothing wrong delivered | Weeks with a rule broken in what was delivered |\n|---|---|---|\n"
        f"| One prompt, no tools, no checker | {f['b_clean']} of {f['weeks']} | {f['b_bad']} |\n"
        f"| The Care Coordinator | {f['a_clean']} of {f['weeks']} | {f['a_bad']} |\n\n"
        f"{f['weeks'] - f['b_clean'] - f['b_bad']} of the one-shot weeks are in neither column: {f['b_errors']} got no reply from the model service (HTTP 503 after three tries) and {f['weeks'] - f['b_clean'] - f['b_bad'] - f['b_errors']} left out a message the week needed.\n\n"
        f"{f['weeks']} invented weeks ({f['weeks'] // 7} of each of 7 kinds), Claude {str(f['model']).capitalize()} tier through Njere Engine (Ebenworks' model gateway), "
        f"temperature {f['temp']}, run {f['when']}. What the one-shot arm delivered: {codes}. The agent's checker refused {f['caught']} faults across {f['repaired']} weeks before anything was delivered. "
        f"The result file is `eval/results/{file_}`; rerun it with `eval/run_eval.py`."
    )


def main() -> None:
    f, e = facts(), latest_eval()
    tests = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()[-1].split()[0]
    t = (ROOT / "tools" / "readme.template.md").read_text()
    t = t.replace("{COMPARISON}", comparison(f, e))
    for k, v in {"MUT_KINDS": f["mut_kinds"], "MUT_APPLIED": f["mut_applied"], "MUT_WEEKS": f["mut_weeks"], "MUT_CAUGHT": f["mut_caught"], "TESTS": tests}.items():
        t = t.replace("{" + k + "}", str(v))
    assert "{" not in t.replace("{COMPARISON}", ""), "an unfilled placeholder is left"
    (ROOT / "README.md").write_text(t)
    print("wrote README.md,", len(t.split()), "words")


if __name__ == "__main__":
    main()
