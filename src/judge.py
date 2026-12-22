"""Scoring: compare a model extraction against clinician gold labels.

The synonym/brand maps below ARE the clinical judgment layer — they encode
what counts as the same problem or the same drug. Keep them here, in code the
clinician owns, not in the model.
"""

from __future__ import annotations

# Clinically-equivalent problem terms -> canonical form.
_PROBLEM_SYNONYMS = {
    "mdd": "major depressive disorder",
    "depression": "major depressive disorder",
    "major depression": "major depressive disorder",
    "gad": "generalized anxiety disorder",
    "anxiety": "generalized anxiety disorder",
    "ptsd": "ptsd",
    "post-traumatic stress disorder": "ptsd",
    "adhd": "adhd",
    "attention deficit hyperactivity disorder": "adhd",
    "trd": "treatment-resistant depression",
}

# Brand -> generic.
_DRUG_SYNONYMS = {
    "lexapro": "escitalopram",
    "zoloft": "sertraline",
    "prozac": "fluoxetine",
    "effexor": "venlafaxine",
    "effexor xr": "venlafaxine",
    "abilify": "aripiprazole",
    "seroquel": "quetiapine",
    "zyprexa": "olanzapine",
    "wellbutrin": "bupropion",
    "wellbutrin xl": "bupropion",
    "vyvanse": "lisdexamfetamine",
    "risperdal": "risperidone",
    "buspar": "buspirone",
    "klonopin": "clonazepam",
    "lamictal": "lamotrigine",
    "minipress": "prazosin",
    "vistaril": "hydroxyzine",
    "atarax": "hydroxyzine",
    "cymbalta": "duloxetine",
    "remeron": "mirtazapine",
    "depakote": "divalproex",
    "clozaril": "clozapine",
    "desyrel": "trazodone",
    "neurontin": "gabapentin",
    "inderal": "propranolol",
}

# Frequency normalization -> canonical token.
_FREQ = {
    "daily": "qd", "qd": "qd", "once daily": "qd", "every morning": "qd",
    "nightly": "qhs", "qhs": "qhs", "at bedtime": "qhs", "every night": "qhs", "hs": "qhs",
    "twice daily": "bid", "bid": "bid", "two times daily": "bid",
    "as needed": "prn", "prn": "prn",
}


import re

_ORAL_RELEASE_RE = re.compile(r"\b(xl|sr|xr|er|dr|cr|la|odt|ir)\b\.?$", re.IGNORECASE)
_DEPOT_RE = re.compile(
    r"\b(sustenna|trinza|hafyera|maintena|asimtufii|consta|aristada|perseris|uzedy|"
    r"decanoate|palmitate|pamoate|lauroxil|enanthate|depot|lai)\b",
    re.IGNORECASE,
)


def _norm(s: str) -> str:
    return " ".join(s.strip().lower().split())


def _canon_problem(p: str) -> str:
    n = _norm(p)
    return _PROBLEM_SYNONYMS.get(n, n)


def _canon_drug(d: str) -> str:
    n = _norm(d)
    if n in _DRUG_SYNONYMS:
        return _DRUG_SYNONYMS[n]
    if _DEPOT_RE.search(n):
        return n
    base = _norm(_ORAL_RELEASE_RE.sub("", n))
    return _DRUG_SYNONYMS.get(base, base)


def _canon_freq(f: str) -> str:
    return _FREQ.get(_norm(f), _norm(f))


def score_problems(pred: list[str], gold: list[str]) -> dict:
    p = {_canon_problem(x) for x in pred}
    g = {_canon_problem(x) for x in gold}
    tp = len(p & g)
    precision = tp / len(p) if p else 0.0
    recall = tp / len(g) if g else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def _dose_eq(a, b) -> bool:
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return False


def score_medications(pred: list[dict], gold: list[dict]) -> dict:
    """Per-gold-med: all-three-fields-match is the exact bar. Dose, omissions, hallucinations,
    and duplicate entries fail the safety gate.

    Matching is one-to-one, so split-dose regimens (same drug, two gold lines) pair correctly
    and a second, conflicting line for a gold drug cannot hide behind the first match."""
    exact = 0
    dose_errors = 0
    omissions = 0
    gold_drugs = {_canon_drug(gmed["drug"]) for gmed in gold}
    hallucinated_meds = sum(
        1 for pmed in pred if _canon_drug(pmed.get("drug", "")) not in gold_drugs
    )
    unused = list(range(len(pred)))
    for gmed in gold:
        gdrug = _canon_drug(gmed["drug"])
        candidates = [i for i in unused if _canon_drug(pred[i].get("drug", "")) == gdrug]
        if not candidates:
            omissions += 1
            continue

        def closeness(i: int) -> tuple[bool, bool]:
            pmed = pred[i]
            return (
                _dose_eq(pmed.get("dose_mg"), gmed["dose_mg"]),
                _canon_freq(pmed.get("frequency", "")) == _canon_freq(gmed["frequency"]),
            )

        best = max(candidates, key=closeness)
        unused.remove(best)
        dose_ok, freq_ok = closeness(best)
        if not dose_ok:
            dose_errors += 1
        if dose_ok and freq_ok:
            exact += 1
    duplicate_meds = sum(1 for i in unused if _canon_drug(pred[i].get("drug", "")) in gold_drugs)
    n = len(gold)
    passed_safety_gate = (
        dose_errors == 0
        and omissions == 0
        and hallucinated_meds == 0
        and duplicate_meds == 0
        and not (n > 0 and len(pred) == 0)
    )
    return {
        "exact_rate": exact / n if n else 0.0,
        "dose_errors": dose_errors,
        "omissions": omissions,
        "hallucinated_meds": hallucinated_meds,
        "duplicate_meds": duplicate_meds,
        "n_gold_meds": n,
        "n_pred_meds": len(pred),
        "passed_safety_gate": passed_safety_gate,
    }
