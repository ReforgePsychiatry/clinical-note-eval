"""Orchestrate: run each model over every case, score, guardrail, report.

Writes results.md (the summary table) and runs/<ts>.jsonl (per-call audit trail:
input, output, latency, score — everything needed to reproduce a claim).

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...   # or: ant auth login
    python run_eval.py
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src import guardrail, judge  # noqa: E402

MODELS = ["claude-haiku-4-5", "claude-sonnet-5"]

# Published $/1M tokens (input, output). Update from platform.claude.com/pricing.
PRICE = {
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-sonnet-5": (3.00, 15.00),
}

ROOT = Path(__file__).parent


def load_cases() -> list[dict]:
    with open(ROOT / "data" / "cases.jsonl") as f:
        return [json.loads(line) for line in f if line.strip()]


def cost_usd(model: str, in_tok: int, out_tok: int) -> float:
    pin, pout = PRICE.get(model, (0.0, 0.0))
    return (in_tok * pin + out_tok * pout) / 1_000_000


def run(models: list[str] | None = None) -> None:
    from src import extract  # noqa: E402

    active_models = models or MODELS
    cases = load_cases()
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    runs_dir = ROOT / "runs"
    runs_dir.mkdir(exist_ok=True)
    audit = open(runs_dir / f"{ts}.jsonl", "w")

    summary = {}
    for model in active_models:
        f1s, med_rates, dose_errs, omissions, hallucinations, gate_passes, gold_meds, guardrail_flags, costs, latencies = [], [], 0, 0, 0, 0, 0, 0, [], []
        for case in cases:
            pred, meta = extract.extract(case["note"], model)
            prob = judge.score_problems(pred["problems"], case["gold"]["problems"])
            meds = judge.score_medications(pred["medications"], case["gold"]["medications"])
            flags = guardrail.check(pred["medications"])

            f1s.append(prob["f1"])
            med_rates.append(meds["exact_rate"])
            dose_errs += meds["dose_errors"]
            omissions += meds["omissions"]
            hallucinations += meds["hallucinated_meds"]
            gold_meds += meds["n_gold_meds"]
            gate_passes += int(meds["passed_safety_gate"])
            guardrail_flags += len(flags)
            costs.append(cost_usd(model, meta["input_tokens"], meta["output_tokens"]))
            latencies.append(meta["latency_s"])

            audit.write(json.dumps({
                "model": model, "case": case["id"], "pred": pred,
                "gold": case["gold"], "problem_score": prob, "med_score": meds,
                "guardrail_flags": flags, "meta": meta,
            }) + "\n")

        summary[model] = {
            "problem_f1": statistics.mean(f1s),
            "med_exact": statistics.mean(med_rates),
            "dose_errors": dose_errs,
            "omissions": omissions,
            "hallucinated_meds": hallucinations,
            "n_gold_meds": gold_meds,
            "safety_gate_pass_rate": gate_passes / len(cases) if cases else 0.0,
            "guardrail_flags": guardrail_flags,
            "cost_per_case": statistics.mean(costs),
            "p50_latency": statistics.median(latencies),
        }

    audit.close()
    write_report(summary, len(cases), ts)


def write_report(summary: dict, n_cases: int, ts: str) -> None:
    lines = [
        "# Results",
        "",
        f"Run `{ts}` over {n_cases} synthetic cases. Regenerate with `python run_eval.py`.",
        "",
        "| Model | Problem-list F1 | Med extraction (exact) | Dose errors | Omissions | Hallucinated meds | Safety gate | Guardrail flags | Cost / case | p50 latency |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for model, s in summary.items():
        lines.append(
            f"| {model} | {s['problem_f1']:.2f} | {s['med_exact']:.2f} | "
            f"{s['dose_errors']} | {s['omissions']} | {s['hallucinated_meds']} | "
            f"{s['safety_gate_pass_rate']:.0%} | {s['guardrail_flags']} | "
            f"${s['cost_per_case']:.4f} | {s['p50_latency']:.2f}s |"
        )
    lines += [
        "",
        "**Dose errors** are the highest-severity failure in the rubric (a wrong mg value). ",
        "**Guardrail flags** are doses outside a plausible range, caught independent of accuracy. ",
        "The right deployment choice weighs accuracy against cost AND against how each model fails — ",
        "a cheaper model with the same dose-error count may be the correct call.",
        "",
        f"Full per-call audit trail: `runs/{ts}.jsonl`.",
    ]
    (ROOT / "results.md").write_text("\n".join(lines) + "\n")
    print(f"Wrote results.md and runs/{ts}.jsonl")
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("(note: ANTHROPIC_API_KEY was set via profile or this was a dry run)")


def run_offline_demo() -> int:
    """Run a deterministic offline safety-gate demo over all 40 synthetic cases."""
    cases = load_cases()
    scenarios = {
        "clean-extractor": lambda c: c["gold"],
        "dose-error-extractor": lambda c: {
            "problems": c["gold"]["problems"],
            "medications": [
                {**m, "dose_mg": float(m["dose_mg"]) * 10} if i == 0 else m
                for i, m in enumerate(c["gold"]["medications"])
            ],
        },
        "omission-extractor": lambda c: {
            "problems": c["gold"]["problems"],
            "medications": c["gold"]["medications"][1:],
        },
        "hallucination-extractor": lambda c: {
            "problems": c["gold"]["problems"],
            "medications": c["gold"]["medications"] + [{"drug": "clozapine", "dose_mg": 100, "frequency": "qhs"}],
        },
    }
    print(f"# Offline Safety-Gate Demo ({len(cases)} synthetic cases)")
    for name, fn in scenarios.items():
        dose_errs = omissions = hallucinations = gate_passes = gold_meds = 0
        for case in cases:
            pred = fn(case)
            meds = judge.score_medications(pred["medications"], case["gold"]["medications"])
            dose_errs += meds["dose_errors"]
            omissions += meds["omissions"]
            hallucinations += meds["hallucinated_meds"]
            gold_meds += meds["n_gold_meds"]
            gate_passes += int(meds["passed_safety_gate"])
        print(
            f"- {name}: n_cases={len(cases)}, n_gold_meds={gold_meds}, "
            f"dose_errors={dose_errs}, omissions={omissions}, "
            f"hallucinated_meds={hallucinations}, safety_gate_pass_rate={gate_passes / len(cases):.0%}"
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline-demo", action="store_true", help="Run deterministic offline demo without API calls.")
    parser.add_argument("--models", nargs="+", default=None, help="Override model IDs (supports claude-*, gpt-*, o1/o3/o4-*, gemini-*).")
    args = parser.parse_args()
    if args.offline_demo:
        return run_offline_demo()
    run(models=args.models)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
