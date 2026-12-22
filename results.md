# Results

Run `20260817T044820Z` over 10 synthetic cases.

Transport: Claude Code CLI on a logged-in Max plan (`haiku` / `sonnet` aliases).
No `ANTHROPIC_API_KEY` was present on this machine. `python run_eval.py` (Anthropic SDK) was not used.

| Model | Problem-list F1 | Med extraction (exact) | Dose errors | Guardrail flags | p50 latency |
|---|---|---|---|---|---|
| haiku | 0.68 | 0.75 | 0 | 2 | 6.05s |
| sonnet | 0.62 | 0.75 | 0 | 3 | 8.84s |

**Dose errors** are the highest-severity failure in the rubric (a wrong mg value). 
**Guardrail flags** are doses outside a plausible range, or a drug with no range on file, caught independent of accuracy.

Cost is omitted: CLI-on-Max has no per-token bill on this run.

Full per-call audit trail: `runs/20260817T044820Z.jsonl` (gitignored).
