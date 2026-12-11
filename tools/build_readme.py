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


PLAIN = {"ungrounded_number": "a number no record holds", "wrong_language": "the wrong language", "claim_mismatch": "a claim that does not fit its record",
         "speculation": "a guess about what someone did"}


def comparison(f: dict, e: dict) -> str:
    if not f["weeks"]:
        return ("`eval/run_eval.py` gives one model the same weeks of care records twice: once as a single prompt with the rules in words, no tools and no checker, "
                "and once through the agent. Both are scored by `coordinator/scoring.py`. Run it with your own endpoint and key; the result file it writes is what the demo and the slides read.")
    codes = ", ".join(f"{PLAIN.get(k, k.replace('_', ' '))} {v}" for k, v in f["b_codes"].items()) or "nothing"
    file_ = sorted((ROOT / "eval" / "results").glob("*.json"), key=lambda p: p.stat().st_mtime)[-1].name
    other = f["weeks"] - f["b_clean"] - f["b_bad"]
    return (
        "Same model, same weeks of care records, same rules, two ways of working: one prompt on its own, and the Care Coordinator. The one-prompt arm gets the whole week in a single prompt "
        "with the rules in words, no tools and no checker, and what it writes counts as delivered. The Care Coordinator counts what passed its checker and what entered the approval queue. "
        "Both are scored by the same rules, in `coordinator/scoring.py`.\n\n"
        "| | Weeks with nothing wrong delivered | Weeks with a rule broken in what was delivered |\n|---|---|---|\n"
        f"| One prompt, no tools, no checker | {f['b_clean']} of {f['weeks']} | {f['b_bad']} |\n"
        f"| The Care Coordinator | {f['a_clean']} of {f['weeks']} | {f['a_bad']} |\n\n"
        f"{other} of the one-prompt weeks are in neither column: {f['b_errors']} produced no result and {other - f['b_errors']} left out a message the week needed.\n\n"
        f"{f['weeks']} weeks of care records ({f['weeks'] // 7} of each of 7 kinds), run {f['when']} at temperature {f['temp']}. What the one-prompt arm delivered: {codes}. "
        f"The Care Coordinator's checker refused {f['caught']} faults across {f['repaired']} weeks before anything was delivered. "
        f"The result file is `eval/results/{file_}`; rerun it with `eval/run_eval.py`."
    )


def main() -> None:
    f, e = facts(), latest_eval()
    tests = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()[-1].split()[0]
    t = (ROOT / "tools" / "readme.template.md").read_text()
    head = (f"On the same {f['weeks']} weeks of care records and the same model, one prompt on its own delivered something that broke a rule in {f['b_bad']} weeks; "
            f"the Care Coordinator did so in {f['a_bad'] or 'none'}. " if f["weeks"] else "")
    t = t.replace("{HEADLINE}", head)
    t = t.replace("{COMPARISON}", comparison(f, e))
    for k, v in {"MUT_KINDS": f["mut_kinds"], "MUT_APPLIED": f["mut_applied"], "MUT_WEEKS": f["mut_weeks"], "MUT_CAUGHT": f["mut_caught"], "TESTS": tests}.items():
        t = t.replace("{" + k + "}", str(v))
    assert "{" not in t.replace("{COMPARISON}", ""), "an unfilled placeholder is left"
    (ROOT / "README.md").write_text(t)
    print("wrote README.md,", len(t.split()), "words")


if __name__ == "__main__":
    main()
