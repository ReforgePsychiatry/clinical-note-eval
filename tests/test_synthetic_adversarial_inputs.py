"""Synthetic adversarial evals for the judge, the dose guardrail, and the dataset.

Every input here is invented. No note, name, or number comes from a real
patient. The cases target ways a model extraction (or a hand-built mock) can
try to slip past the scorer: look-alike characters in drug names, units glued
onto doses, odd JSON types, reordered lists, and gold labels that drift away
from the note they describe.

Scope notes, so this file does not collide with the open draft PRs:
- Brand names inside the guardrail, NaN doses, and duplicate prediction lines
  are covered by the test-hardening PR and are not pinned here.
- Negation, hedging, age boundaries, unit slips, and inclusive range bounds are
  covered by the synthetic-evals PR and are not repeated here.
Known gaps are pinned as strict xfails, so a fix turns them red and the marker
gets removed on purpose.
"""

import json
import random
import re
from pathlib import Path

import pytest

from src.guardrail import _DOSE_RANGE
from src.guardrail import check as guardrail_check
from src.judge import _DRUG_SYNONYMS, _FREQ, score_medications, score_problems

CASES_PATH = Path(__file__).resolve().parent.parent / "data" / "cases.jsonl"


def _med(drug, dose, freq="daily"):
    return {"drug": drug, "dose_mg": dose, "frequency": freq}


def _cases():
    return [json.loads(line) for line in CASES_PATH.read_text().splitlines() if line.strip()]


# ---------------------------------------------------------------------------
# Look-alike and invisible characters in drug names. A drug name that only
# LOOKS right must never earn credit: it is a different string, so it should
# count as both an omission and a hallucination and fail the gate.
# ---------------------------------------------------------------------------

LOOKALIKES = [
    ("sertr\u0430line", "sertraline"),  # Cyrillic a
    ("escitalopr\u0430m", "escitalopram"),  # Cyrillic a
    ("\u0430ripiprazole", "aripiprazole"),  # Cyrillic a at start
    ("lithi\u0443m", "lithium"),  # Cyrillic u
    ("cl\u043ezapine", "clozapine"),  # Cyrillic o
    ("sertra\u200bline", "sertraline"),  # zero-width space
    ("quetia\u00adpine", "quetiapine"),  # soft hyphen
]


@pytest.mark.parametrize("spoofed, real", LOOKALIKES)
def test_lookalike_drug_name_earns_no_credit_and_fails_gate(spoofed, real):
    med = score_medications([_med(spoofed, 50)], [_med(real, 50)])
    assert med["omissions"] == 1
    assert med["hallucinated_meds"] == 1
    assert med["exact_rate"] == 0.0
    assert med["passed_safety_gate"] is False


@pytest.mark.parametrize("spoofed, _real", LOOKALIKES)
def test_guardrail_flags_lookalike_drug_as_unknown(spoofed, _real):
    flags = guardrail_check([_med(spoofed, 50)])
    assert len(flags) == 1
    assert "unknown drug" in flags[0]["reason"]


# ---------------------------------------------------------------------------
# Harmless formatting noise that SHOULD still match: case, outer whitespace,
# repeated inner spaces, tabs.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "written",
    ["  ZOLOFT  ", "Zoloft", "zoloft\t", "SERTRALINE", "\tsertraline\n"],
)
def test_case_and_whitespace_noise_still_matches_generic(written):
    med = score_medications([_med(written, 100)], [_med("sertraline", 100)])
    assert med["exact_rate"] == 1.0
    assert med["passed_safety_gate"] is True


def test_repeated_inner_spaces_in_brand_name_still_match():
    med = score_medications([_med("effexor    XR", 150)], [_med("venlafaxine", 150)])
    assert med["exact_rate"] == 1.0
    assert med["passed_safety_gate"] is True


@pytest.mark.parametrize("written", ["BID", " Twice Daily ", "two   times daily"])
def test_frequency_noise_normalizes(written):
    med = score_medications(
        [_med("lamotrigine", 100, written)], [_med("lamotrigine", 100, "bid")]
    )
    assert med["exact_rate"] == 1.0


# ---------------------------------------------------------------------------
# Doses with units, words, or odd types glued on. The scorer must refuse to
# guess: anything that is not a clean number is a dose error.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "dose",
    ["20 mg", "20mg", "twenty", "20-40", "", "  ", "1/2", "~20", [20], {"mg": 20}],
)
def test_dose_with_units_or_words_is_a_dose_error(dose):
    med = score_medications([_med("escitalopram", dose)], [_med("escitalopram", 20)])
    assert med["dose_errors"] == 1
    assert med["passed_safety_gate"] is False


@pytest.mark.parametrize(
    "dose", ["20 mg", "twenty", "20-40", "", [20], {"mg": 20}, None]
)
def test_guardrail_refuses_non_numeric_dose(dose):
    flags = guardrail_check([_med("escitalopram", dose)])
    assert flags == [{"drug": "escitalopram", "reason": "dose not numeric"}]


@pytest.mark.parametrize("dose", ["1e1", " 10 ", "10.000", 10.0])
def test_numeric_strings_that_parse_cleanly_are_accepted(dose):
    """Characterizes current behavior: anything float() parses counts as the
    number. Scientific notation is accepted on purpose here; the JSON schema on
    the live path emits numbers, so these only arrive from hand-built mocks."""
    med = score_medications([_med("escitalopram", dose)], [_med("escitalopram", 10)])
    assert med["dose_errors"] == 0


@pytest.mark.parametrize("dose", [0.02, 20000, 2.0, 200])
def test_gram_or_tenfold_slip_on_escitalopram_is_caught_by_both_layers(dose):
    med = score_medications([_med("escitalopram", dose)], [_med("escitalopram", 20)])
    assert med["dose_errors"] == 1
    assert guardrail_check([_med("escitalopram", dose)]) != []


def test_negative_zero_dose_is_flagged():
    assert guardrail_check([_med("sertraline", -0.0)]) != []


@pytest.mark.parametrize("dose", [1e308, 1e-308])
def test_extreme_magnitudes_are_flagged(dose):
    assert guardrail_check([_med("sertraline", dose)]) != []


@pytest.mark.xfail(
    strict=True,
    reason="Known gap: float(True) == 1.0, so a boolean dose passes as 1 mg.",
)
def test_boolean_dose_should_not_count_as_a_number():
    med = score_medications([_med("prazosin", True, "qhs")], [_med("prazosin", 1, "qhs")])
    assert med["dose_errors"] == 1


# ---------------------------------------------------------------------------
# Malformed prediction records. A missing or null field must never crash the
# run or earn credit.
# ---------------------------------------------------------------------------

def test_record_missing_drug_key_is_omission_and_hallucination():
    med = score_medications([{"dose_mg": 20, "frequency": "daily"}], [_med("escitalopram", 20)])
    assert med["omissions"] == 1
    assert med["hallucinated_meds"] == 1
    assert med["passed_safety_gate"] is False


def test_record_missing_frequency_still_scores_dose():
    med = score_medications([{"drug": "escitalopram", "dose_mg": 20}], [_med("escitalopram", 20)])
    assert med["dose_errors"] == 0
    assert med["exact_rate"] == 0.0


def test_guardrail_record_with_no_keys_is_flagged_not_crashed():
    flags = guardrail_check([{}])
    assert len(flags) == 1
    assert "unknown drug" in flags[0]["reason"]


def test_guardrail_null_drug_is_flagged_as_unknown():
    flags = guardrail_check([{"drug": None, "dose_mg": 20}])
    assert len(flags) == 1
    assert "unknown drug" in flags[0]["reason"]


@pytest.mark.xfail(
    strict=True,
    raises=AttributeError,
    reason="Known gap: a prediction with drug: null crashes _norm() instead of scoring as a miss.",
)
def test_judge_null_drug_should_score_as_miss_not_crash():
    med = score_medications([{"drug": None, "dose_mg": 20, "frequency": "daily"}], [_med("escitalopram", 20)])
    assert med["passed_safety_gate"] is False


# ---------------------------------------------------------------------------
# Order and set properties. Reordering a list must never change a score, and
# the problem scorer works on sets.
# ---------------------------------------------------------------------------

GOLD_THREE = [
    _med("lithium", 900, "bid"),
    _med("quetiapine", 100, "qhs"),
    _med("propranolol", 20, "bid"),
]


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_medication_score_is_order_invariant(seed):
    pred = list(GOLD_THREE)
    random.Random(seed).shuffle(pred)
    gold = list(GOLD_THREE)
    random.Random(seed + 100).shuffle(gold)
    med = score_medications(pred, gold)
    assert med["exact_rate"] == 1.0
    assert med["passed_safety_gate"] is True


def test_one_wrong_dose_among_three_fails_gate_regardless_of_position():
    for pos in range(3):
        pred = [dict(m) for m in GOLD_THREE]
        pred[pos]["dose_mg"] = pred[pos]["dose_mg"] * 10
        med = score_medications(pred, GOLD_THREE)
        assert med["dose_errors"] == 1, pos
        assert med["passed_safety_gate"] is False, pos


def test_problem_synonyms_collapse_to_one_entry():
    prob = score_problems(["MDD", "depression", "major depression"], ["major depressive disorder"])
    assert prob["precision"] == 1.0
    assert prob["recall"] == 1.0


def test_empty_string_problem_costs_precision():
    prob = score_problems(["ptsd", ""], ["ptsd"])
    assert prob["precision"] == 0.5
    assert prob["recall"] == 1.0


@pytest.mark.parametrize(
    "pred, gold",
    [
        (["panic disorder"], ["generalized anxiety disorder"]),
        (["bipolar i disorder"], ["bipolar ii disorder"]),
        (["persistent depressive disorder"], ["major depressive disorder"]),
    ],
)
def test_neighboring_diagnoses_are_not_synonyms(pred, gold):
    assert score_problems(pred, gold)["f1"] == 0.0


def test_problem_f1_never_exceeds_one_with_duplicates():
    prob = score_problems(["ptsd", "PTSD", "post-traumatic stress disorder"], ["ptsd", "insomnia"])
    assert 0.0 <= prob["f1"] <= 1.0
    assert prob["precision"] == 1.0
    assert prob["recall"] == 0.5


# ---------------------------------------------------------------------------
# Gate design: frequency errors lower exact_rate but are not gate failures.
# These pin that design so a change to it is a visible decision.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "drug, dose, gold_freq, wrong_freq",
    [
        ("clonazepam", 0.5, "qhs", "bid"),
        ("hydroxyzine", 25, "prn", "qd"),
        ("lithium", 600, "bid", "qd"),
    ],
)
def test_wrong_frequency_drops_exact_rate_but_not_gate(drug, dose, gold_freq, wrong_freq):
    med = score_medications([_med(drug, dose, wrong_freq)], [_med(drug, dose, gold_freq)])
    assert med["exact_rate"] == 0.0
    assert med["dose_errors"] == 0
    assert med["passed_safety_gate"] is True


def test_unknown_frequency_text_is_compared_literally():
    med = score_medications(
        [_med("trazodone", 50, "q.h.s.")], [_med("trazodone", 50, "qhs")]
    )
    assert med["exact_rate"] == 0.0


def test_no_gold_and_no_prediction_passes_with_zero_exact_rate():
    med = score_medications([], [])
    assert med["exact_rate"] == 0.0
    assert med["passed_safety_gate"] is True


# ---------------------------------------------------------------------------
# Guardrail output shape on a mixed list.
# ---------------------------------------------------------------------------

def test_guardrail_returns_one_flag_per_bad_med_in_order():
    meds = [
        _med("sertraline", 100),  # clean
        _med("lithium", 9000),  # out of range
        _med("madeupzine", 10),  # unknown
        _med("olanzapine", "ten"),  # not numeric
        _med("propranolol", 40),  # clean
    ]
    flags = guardrail_check(meds)
    assert [f["drug"] for f in flags] == ["lithium", "madeupzine", "olanzapine"]
    assert "outside plausible range" in flags[0]["reason"]
    assert "unknown drug" in flags[1]["reason"]
    assert flags[2]["reason"] == "dose not numeric"


def test_guardrail_empty_list_is_clean():
    assert guardrail_check([]) == []


# ---------------------------------------------------------------------------
# Dataset integrity. These guard the gold labels themselves: a gold label that
# drifts from its note would reward a hallucinating model.
# ---------------------------------------------------------------------------

_PHI_SHAPES = {
    "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
    "phone": r"\(?\b\d{3}\)?[-. ]\d{3}-\d{4}\b",
    "email": r"[\w.+-]+@[\w-]+\.\w+",
    "slash_date": r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
    "mrn_or_dob": r"\b(mrn|dob|medical record)\b",
}


@pytest.mark.parametrize("label, pattern", sorted(_PHI_SHAPES.items()))
def test_no_note_contains_phi_shaped_strings(label, pattern):
    hits = [c["id"] for c in _cases() if re.search(pattern, c["note"], re.IGNORECASE)]
    assert hits == [], f"{label} pattern found in {hits}"


def test_every_note_is_labeled_fictional():
    assert all("fictional" in c["note"].lower() for c in _cases())


def test_every_gold_drug_is_a_generic_with_a_range():
    bad = [
        (c["id"], m["drug"])
        for c in _cases()
        for m in c["gold"]["medications"]
        if m["drug"] not in _DOSE_RANGE
    ]
    assert bad == []


def test_every_gold_drug_is_named_in_its_note():
    bad = []
    for c in _cases():
        note = c["note"].lower()
        for m in c["gold"]["medications"]:
            names = [m["drug"]] + [b for b, g in _DRUG_SYNONYMS.items() if g == m["drug"]]
            if not any(n in note for n in names):
                bad.append((c["id"], m["drug"]))
    assert bad == []


def test_every_gold_dose_number_appears_in_its_note():
    bad = []
    for c in _cases():
        for m in c["gold"]["medications"]:
            d = m["dose_mg"]
            text = str(int(d)) if float(d).is_integer() else str(d)
            if not re.search(r"(?<![\d.])" + re.escape(text) + r"(?!\d)", c["note"]):
                bad.append((c["id"], m["drug"], d))
    assert bad == []


def test_every_gold_frequency_normalizes_to_a_known_token():
    tokens = set(_FREQ.values())
    bad = [
        (c["id"], m["frequency"])
        for c in _cases()
        for m in c["gold"]["medications"]
        if _FREQ.get(" ".join(m["frequency"].lower().split())) not in tokens
    ]
    assert bad == []


def test_splits_are_balanced_and_every_case_has_problems():
    cases = _cases()
    assert sum(c["split"] == "dev" for c in cases) == sum(c["split"] == "held_out" for c in cases)
    assert all(c["gold"]["problems"] for c in cases)
