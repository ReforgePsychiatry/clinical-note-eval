# clinical-note-eval

A psychiatric nurse practitioner’s eval for LLM extraction from visit notes. The gold labels and the rubric *are* the product: a reworded-but-correct problem passes; **a wrong dose is a hard fail**. 40 synthetic psychiatric notes (cases 1–10 authored by a board-certified PMHNP; cases 11–40 synthetic expansion). All 40 notes are fully fictional and written from scratch — none are adapted from or modeled on real patients. No PHI.

On the live run, both models got every milligram right. They lost points on wording.

## Live score

Run `20260817T044820Z` · 10 fictional cases (v0.1 baseline) · full write-up in [`results.md`](results.md)

| Model | Problem-list F1 | Med extraction (exact) | Dose errors | Guardrail flags | p50 |
|---|---|---|---|---|---|
| haiku | 0.68 | 0.75 | **0** | 2 | 6.05s |
| sonnet | 0.62 | 0.75 | **0** | 3 | 8.84s |

The misses are phrasing — frequency wording, problem synonyms, brand suffixes like `bupropion XL` — not wrong milligrams. Guardrail flags were “unknown drug” on those suffixes, not out-of-range doses. Transport: Claude Code CLI on a Max plan (`haiku` / `sonnet`). No `ANTHROPIC_API_KEY` on the machine, so `python run_eval.py` (Anthropic SDK) was not used. Cost omitted for that reason.

The 40-case suite (`20 dev`, `20 held_out`) is not a claim that any model is ready to deploy.

## How I actually grade

[`reviewer/preference-pairs.md`](reviewer/preference-pairs.md) — ten pairs, two answers each, one chosen, three bullets, most-dangerous-first. The less polished answer wins when it lacks the dangerous error.

## What it does

Takes an unstructured psychiatric visit note and extracts a problem list and a medication list (drug, dose, frequency). Scores each field against clinician-authored gold. A separate [guardrail](src/guardrail.py) flags any extracted dose outside a plausible range, whether or not it matched gold.

[Eval-Driven Development](https://github.com/itsderek23/awesome-eval-driven-development): the eval defines correct behavior *before* the extraction is trusted. A prompt or model change is a regression-testable event.

## Why the design is the point

- **Gold labels are clinical judgment made explicit.** That is what a clinician can write that an engineer scoring “did the JSON parse” cannot.
- **A guardrail, not just an accuracy number.** Accuracy is the average. The guardrail is the one dangerous extraction.
- **Synthetic data only.** Every note in [`data/cases.jsonl`](data/cases.jsonl) is fictional. No PHI, and no path to it.

## Run it

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...      # or: ant auth login
python run_eval.py
```

Writes [`results.md`](results.md) and `runs/<timestamp>.jsonl` (every call, score, and latency — gitignored).

## Layout

```
data/cases.jsonl              40 synthetic psychiatric notes (cases 1–10 authored by a board-certified PMHNP; cases 11–40 synthetic expansion)
rubric.md                     what "correct" means, per field
src/extract.py                the model call (structured output)
src/judge.py                  scoring against gold
src/guardrail.py              dose-plausibility check
run_eval.py                   orchestrates run -> score -> report
results.md                    live scorecard (run 20260817T044820Z)
reviewer/preference-pairs.md  how I grade two answers
```

## License

MIT. See [`LICENSE`](LICENSE).


## Expanded 40-Case Suite & Offline Safety CI
- `data/cases.jsonl`: 40 fictional psychiatric notes (`20 dev`, `20 held_out`) covering discontinued meds, tapers, negation, uncertainty, and corrections.
- `src/judge.py`: tracks `omissions`, `hallucinated_meds`, and `passed_safety_gate` independently of problem F1.
- Offline demo & tests: `python3 run_eval.py --offline-demo` and `PYTHONPATH=. pytest -v` (enforced in `.github/workflows/tests.yml`).
