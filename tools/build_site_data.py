#!/usr/bin/env python3
"""Write site/data.json from the recorded runs, the fictional weeks, the mutation test and the comparison results.

    python3 tools/build_site_data.py

The page replays these recordings; it never runs a model. Everything the page shows as measured comes from here.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from coordinator import mutation  # noqa: E402
from coordinator.cases import SHOWCASE, showcase_case  # noqa: E402
from coordinator.standin import compose_note  # noqa: E402
from coordinator.verifier import verify_note  # noqa: E402

NAMES = {"ordinary": "An ordinary week", "tablet-and-knee": "Tablet and knee", "hard-morning": "A hard morning"}
PRESETS = [
    ("done_as_plan", "A finished act written as a plan", "m_done_as_plan"),
    ("hedged_guess", "A guess about what she did", "m_hedged_guess"),
    ("stale_plan", "A plan that was already replaced", "m_stale_plan"),
    ("consent_leak", "A mood line for a member who did not agree", "m_consent_leak"),
    ("invented_number", "An invented number", "m_invented_number"),
    ("diagnosis", "A diagnosis added", "m_diagnosis"),
    ("no_citation", "A statement with no record behind it", "m_uncited"),
]


def preset_statements(case: dict, member: dict, fn_name: str) -> list[dict] | None:
    base = compose_note(case, member)
    broken = getattr(mutation, fn_name)(case, member, copy.deepcopy(base))
    if broken is None:
        return None
    changed = [s for i, s in enumerate(broken) if i >= len(base) or s != base[i]]
    return changed[:2] or None


DROP_KEYS = {"provider", "providers", "model_tier"}  # which service answered a call is not shown on the page


def display_copy(x):
    """The copy the page shows: record sources and names without the parenthesised notes the generator adds, and no per-call service names."""
    if isinstance(x, dict):
        return {k: display_copy(v) for k, v in x.items() if k not in DROP_KEYS}
    if isinstance(x, list):
        return [display_copy(v) for v in x]
    if isinstance(x, str):
        return x.replace(" (fictional)", "")
    return x


def main() -> None:
    cases, recordings = {}, {}
    for name in SHOWCASE:
        case = showcase_case(name)
        cases[name] = {k: case[k] for k in ("id", "week", "parent", "members", "meds", "events", "doses", "care_plan", "appointments", "traps")}
        rec = json.loads((ROOT / "recordings" / f"{name}.json").read_text())
        recordings[name] = rec

    presets: dict[str, dict[str, list]] = {}
    for name in SHOWCASE:
        case = showcase_case(name)
        presets[name] = {}
        for key, label, fn in PRESETS:
            for member in case["members"]:
                st = preset_statements(case, member, fn)
                if not st:
                    continue
                codes = [v.code for v in verify_note(case, member["id"], copy.deepcopy(st))]
                if codes:
                    presets[name].setdefault("items", []).append({"key": key, "label": label, "member_id": member["id"], "statements": st, "expect": codes})

    out = {"names": NAMES, "cases": cases, "recordings": recordings, "presets": presets, "mutation": mutation.run()}
    for f in sorted((ROOT / "eval" / "results").glob("*.json")):
        out.setdefault("eval", {})[f.stem] = json.loads(f.read_text())
    dest = ROOT / "site" / "data.json"
    dest.write_text(json.dumps(display_copy(out), ensure_ascii=False, separators=(",", ":")))
    print(f"wrote {dest.relative_to(ROOT)} ({dest.stat().st_size // 1024} KB), presets {[len(v.get('items', [])) for v in presets.values()]}")


if __name__ == "__main__":
    main()
