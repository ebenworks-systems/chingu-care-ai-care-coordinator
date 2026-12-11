#!/usr/bin/env python3
"""Record agent runs on the showcase weeks with a real model, for the site to replay.

    LLM_BASE_URL=... LLM_API_KEY=... python3 tools/record.py [name ...] [--model sonnet]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from coordinator.agent import run_agent  # noqa: E402
from coordinator.cases import SHOWCASE, showcase_case  # noqa: E402
from coordinator.llm import HttpModel  # noqa: E402
from coordinator.scoring import score_agent_run  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", default=list(SHOWCASE))
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "recordings"))
    a = ap.parse_args()
    for name in a.names:
        case = showcase_case(name)
        run = run_agent(case, HttpModel(model=a.model))
        run["score"] = score_agent_run(case, run)
        run["recorded"] = time.strftime("%Y-%m-%d %H:%M KST", time.localtime())
        run["model_tier"] = a.model
        Path(a.out).mkdir(parents=True, exist_ok=True)
        (Path(a.out) / f"{name}.json").write_text(json.dumps(run, indent=1, ensure_ascii=False))
        s = run["score"]
        print(name, "finished" if run["finished"] else "NOT finished", "passed" if s["passed"] else "NOT passed", run["steps"], "calls", run["providers"], flush=True)


if __name__ == "__main__":
    main()
