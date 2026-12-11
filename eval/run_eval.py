#!/usr/bin/env python3
"""The measured comparison: the one-shot baseline against the agent, same model, same weeks.

    LLM_BASE_URL=http://127.0.0.1:18555 LLM_API_KEY=<local token> python3 eval/run_eval.py --out eval/results/run.json

Every week is fictional. Both arms are scored by coordinator/scoring.py. The baseline's output is delivered as
written; the agent's notes and messages are delivered only after the checker passed them.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from coordinator.agent import run_agent  # noqa: E402
from coordinator.baseline import run_baseline  # noqa: E402
from coordinator.cases import evaluation_suite  # noqa: E402
from coordinator.llm import HttpModel, ModelError  # noqa: E402
from coordinator.scoring import score_agent_run  # noqa: E402


def one(case, arm, model_name, temperature):
    model = HttpModel(model=model_name, temperature=temperature)
    t0 = time.time()
    try:
        if arm == "baseline":
            res = run_baseline(case, model)
        else:
            run = run_agent(case, model)
            res = score_agent_run(case, run)
            res["usage"] = run["usage"]
            res["providers"] = run["providers"]
            res["steps"] = run["steps"]
    except ModelError as exc:
        res = {"case_id": case["id"], "passed": False, "error": str(exc), "delivered_violations": [], "coverage": {}}
    res["arm"] = arm
    res["seconds"] = round(time.time() - t0, 1)
    return res


def summarise(results):
    out = {}
    for arm in ("baseline", "agent"):
        rs = [r for r in results if r["arm"] == arm]
        if not rs:
            continue
        codes: dict[str, int] = {}
        for r in rs:
            for v in r.get("delivered_violations", []):
                codes[v["code"]] = codes.get(v["code"], 0) + 1
        cov_fail = sum(1 for r in rs if not r.get("coverage_ok", True))
        out[arm] = {
            "weeks": len(rs),
            "passed": sum(1 for r in rs if r["passed"]),
            "weeks_with_a_delivered_violation": sum(1 for r in rs if r.get("delivered_violations")),
            "delivered_violations_by_code": dict(sorted(codes.items(), key=lambda kv: -kv[1])),
            "weeks_missing_a_needed_action_or_statement": cov_fail,
            "errors": sum(1 for r in rs if r.get("error")),
            "prompt_tokens": sum(int((r.get("usage") or {}).get("prompt_tokens", 0) or 0) for r in rs),
            "completion_tokens": sum(int((r.get("usage") or {}).get("completion_tokens", 0) or 0) for r in rs),
        }
        if arm == "agent":
            out[arm]["violations_caught_before_delivery"] = sum(r.get("violations_caught_before_delivery", 0) for r in rs)
            out[arm]["weeks_that_needed_a_repair"] = sum(1 for r in rs if r.get("violations_caught_before_delivery", 0) > 0)
            out[arm]["notes_held_for_a_person"] = sum(len(r.get("held_notes", [])) for r in rs)
            out[arm]["model_calls"] = sum(r.get("steps", 0) for r in rs)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-type", type=int, default=3)
    ap.add_argument("--arms", default="baseline,agent")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--temperature", type=float, default=0.4)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cases = evaluation_suite(a.per_type)
    jobs = [(c, arm) for c in cases for arm in a.arms.split(",")]
    started = time.strftime("%Y-%m-%d %H:%M:%S KST", time.localtime())
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        results = list(ex.map(lambda j: one(j[0], j[1], a.model, a.temperature), jobs))
    summary = summarise(results)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"started": started, "model_tier": a.model, "temperature": a.temperature, "per_type": a.per_type, "summary": summary, "results": results}, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
