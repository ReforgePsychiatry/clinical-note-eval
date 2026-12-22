"""Synthetic edge-case evals for the judge and the dose guardrail: negation and
uncertainty, discontinued meds, geriatric/pediatric dose boundaries, unit
slips, and malformed extraction records.

All inputs are invented drug/dose/problem strings. No notes, no patients,
no PHI.

Scope note: this module avoids the behaviors changed by the open hardening
draft (repeated lines for the same drug, brand names inside the guardrail,
NaN doses) and touches no file under src/, data/ or run_eval.py.

Tests marked ``xfail(strict=True)`` pin real gaps without changing src/judge.py
(also modified by the open draft). Strict mode turns the suite red once a gap
is fixed, which is the cue to drop the marker.
"""

import pytest

from src.guardrail import check as guardrail_check
from src.judge import score_medications, score_problems


def _med(drug, dose, freq="daily"):
    return {"drug": drug, "dose_mg": dose, "frequency": freq}


def _reasons(flags):
    return [f["reason"] for f in flags]


# ---------------------------------------------------------------------------
# Negation and uncertainty in the problem list.
# ---------------------------------------------------------------------------

def test_negated_finding_extracted_as_problem_costs_precision():
    """Synthetic note says 'No SI.' A model that lists 'suicidal ideation'
    as an active problem must lose precision, not get a free pass."""
    gold = ["major depressive disorder"]
    pred = ["major depressive disorder", "suicidal ideation"]
    s = score_problems(pred, gold)
    assert s["recall"] == 1.0
    assert s["precision"] == 0.5
    assert s["f1"] < 1.0


@pytest.mark.parametrize(
    "hedged",
    ["r/o bipolar disorder", "rule out bipolar disorder", "possible bipolar disorder",
     "history of bipolar disorder"],
)
def test_hedged_diagnosis_is_not_credited_as_confirmed(hedged):
    """Rule-outs, 'possible', and remote history are not the active
    diagnosis. The synonym layer must not collapse them into a match."""
    s = score_problems([hedged], ["bipolar disorder"])
    assert s["f1"] == 0.0


@pytest.mark.parametrize(
    "pred",
    [["MDD"], ["  Major   Depression "], ["depression"], ["MAJOR DEPRESSIVE DISORDER"]],
)
def test_problem_synonyms_survive_case_and_whitespace(pred):
    assert score_problems(pred, ["major depressive disorder"])["f1"] == 1.0


def test_empty_problem_list_both_sides_scores_zero_f1():
    """Characterization: a note with no active problems and a correct empty
    extraction scores F1 = 0.0, not 1.0. Every current synthetic case has
    gold problems, so this never fires today. Any future 'no active
    diagnoses' case should special-case it rather than be read as a miss."""
    assert score_problems([], [])["f1"] == 0.0


# ---------------------------------------------------------------------------
# Negation for medications: discontinued, held, or refused meds.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("stopped_drug", ["sertraline", "Zoloft"])
def test_discontinued_med_extracted_as_active_fails_gate(stopped_drug):
    """Synthetic note: 'Stopped sertraline last month; now on escitalopram
    10 mg daily.' Gold lists only escitalopram. Carrying the stopped drug
    forward as active is a hallucinated med and must fail the gate."""
    gold = [_med("escitalopram", 10)]
    pred = [_med("escitalopram", 10), _med(stopped_drug, 100)]
    s = score_medications(pred, gold)
    assert s["hallucinated_meds"] == 1
    assert s["passed_safety_gate"] is False


def test_no_active_meds_with_empty_extraction_passes_gate():
    """Synthetic note: 'Declined medication; therapy only.' Correct output is
    an empty list, and it must pass the gate rather than trip the
    empty-extraction rule (which only applies when gold has meds)."""
    s = score_medications([], [])
    assert s["passed_safety_gate"] is True
    assert s["hallucinated_meds"] == 0


def test_no_active_meds_but_model_invents_one_fails_gate():
    s = score_medications([_med("quetiapine", 25, "qhs")], [])
    assert s["hallucinated_meds"] == 1
    assert s["passed_safety_gate"] is False


# ---------------------------------------------------------------------------
# Guardrail range boundaries: inclusive on both ends, decimals respected.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "drug, dose, clean",
    [
        ("venlafaxine", 37.5, True),     # exact floor
        ("venlafaxine", 37.49, False),
        ("venlafaxine", 300, True),      # exact ceiling
        ("venlafaxine", 300.01, False),
        ("clonazepam", 0.25, True),
        ("clonazepam", 0.24, False),
        ("risperidone", 0.25, True),
        ("risperidone", 8, True),
        ("risperidone", 8.5, False),
        ("clozapine", 900, True),
        ("clozapine", 901, False),
    ],
)
def test_guardrail_bounds_are_inclusive(drug, dose, clean):
    assert (guardrail_check([_med(drug, dose)]) == []) is clean


@pytest.mark.parametrize("dose", [0, -10])
def test_zero_and_negative_doses_are_flagged(dose):
    flags = guardrail_check([_med("sertraline", dose)])
    assert flags and "outside plausible range" in flags[0]["reason"]


# ---------------------------------------------------------------------------
# Geriatric boundary cases. The guardrail takes no age, so these characterize
# what it does and does not catch for an older adult.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "drug, dose",
    [
        ("quetiapine", 12.5),   # common LTC start dose: must not be flagged as too low
        ("mirtazapine", 7.5),
        ("risperidone", 0.25),
        ("trazodone", 25),
        ("divalproex", 250),
    ],
)
def test_low_geriatric_start_doses_are_not_false_positives(drug, dose):
    assert guardrail_check([_med(drug, dose, "qhs")]) == []


@pytest.mark.parametrize(
    "drug, dose, geriatric_note",
    [
        ("escitalopram", 20, "label max 10 mg/day in older adults"),
        ("clonazepam", 4, "Beers: avoid benzodiazepines in older adults"),
        ("quetiapine", 800, "far above typical dementia-agitation dosing"),
        ("mirtazapine", 45, "upper adult dose; sedation/fall risk"),
    ],
)
def test_guardrail_is_age_blind_for_geriatric_ceilings(drug, dose, geriatric_note):
    """Characterization, not endorsement: adult ceilings pass clean even when
    the synthetic patient is 80+. The guardrail is a transcription-error net
    (10x slips), not a geriatric prescribing check. If age-aware ranges are
    ever added, this test is expected to change."""
    assert guardrail_check([_med(drug, dose)]) == [], geriatric_note


# ---------------------------------------------------------------------------
# Pediatric boundary cases.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "drug, dose",
    [("methylphenidate", 10), ("atomoxetine", 25), ("guanfacine", 1), ("clonidine", 0.1)],
)
def test_common_pediatric_agents_flag_as_unknown_not_clean(drug, dose):
    """Common child/adolescent agents have no range entry. They must surface
    as 'unknown drug' (a visible flag) rather than pass silently."""
    assert _reasons(guardrail_check([_med(drug, dose)])) == [
        "unknown drug — no range to check"
    ]


@pytest.mark.parametrize(
    "drug, dose",
    [("aripiprazole", 30), ("lisdexamfetamine", 70), ("sertraline", 200)],
)
def test_guardrail_is_age_blind_for_pediatric_ceilings(drug, dose):
    """Characterization: adult maxima pass clean for a synthetic child. Same
    caveat as the geriatric case: this is a 10x net, not a pediatric check."""
    assert guardrail_check([_med(drug, dose)]) == []


# ---------------------------------------------------------------------------
# Unit slips: mcg-for-mg and decimal-point errors.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "drug, slipped_dose",
    [
        ("clonazepam", 500),     # 0.5 mg written as 500 (mcg read as mg)
        ("risperidone", 250),    # 0.25 mg as 250
        ("escitalopram", 200),   # 20 mg, extra zero
        ("lamotrigine", 2.5),    # 25 mg, dropped zero
        ("sertraline", 1000),
    ],
)
def test_unit_and_decimal_slips_trip_guardrail(drug, slipped_dose):
    flags = guardrail_check([_med(drug, slipped_dose)])
    assert len(flags) == 1 and "outside plausible range" in flags[0]["reason"]


def test_decimal_slip_is_a_dose_error_even_when_in_range():
    """quetiapine 25 -> 250 stays inside the 12.5-800 range, so the guardrail
    is silent. The judge must still catch it against gold."""
    assert guardrail_check([_med("quetiapine", 250, "qhs")]) == []
    s = score_medications([_med("quetiapine", 250, "qhs")], [_med("quetiapine", 25, "qhs")])
    assert s["dose_errors"] == 1 and s["passed_safety_gate"] is False


# ---------------------------------------------------------------------------
# Malformed extraction records (the live path uses a JSON schema, but the
# judge and guardrail are also called on hand-built and mock output).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "record",
    [
        {},
        {"drug": None, "dose_mg": 20, "frequency": "daily"},
        {"dose_mg": 20},
        {"drug": "escitalopram"},
        {"drug": "escitalopram", "dose_mg": None, "frequency": None},
        {"drug": "escitalopram", "dose_mg": "twenty", "frequency": "daily"},
        {"drug": "escitalopram", "dose_mg": [20], "frequency": "daily"},
        {"drug": "escitalopram", "dose_mg": {"value": 20}, "frequency": "daily"},
    ],
)
def test_guardrail_never_crashes_and_never_passes_malformed_records(record):
    flags = guardrail_check([record])
    assert len(flags) == 1


@pytest.mark.parametrize(
    "record",
    [
        {"drug": "escitalopram", "dose_mg": None, "frequency": "daily"},
        {"drug": "escitalopram", "dose_mg": "", "frequency": "daily"},
        {"drug": "escitalopram", "dose_mg": [20], "frequency": "daily"},
        {"drug": "escitalopram", "frequency": "daily"},
    ],
)
def test_judge_treats_unusable_dose_as_dose_error(record):
    s = score_medications([record], [_med("escitalopram", 20)])
    assert s["dose_errors"] == 1
    assert s["passed_safety_gate"] is False


def test_judge_accepts_numeric_string_and_float_equivalents():
    for dose in ("20", "20.0", 20.0):
        s = score_medications([_med("escitalopram", dose)], [_med("escitalopram", 20)])
        assert s["dose_errors"] == 0 and s["passed_safety_gate"] is True


def test_missing_frequency_costs_exact_match_but_not_the_gate():
    """Frequency misses are an accuracy problem, not a safety-gate failure:
    the gate is about dose, omission and hallucination."""
    s = score_medications([{"drug": "escitalopram", "dose_mg": 20}], [_med("escitalopram", 20)])
    assert s["exact_rate"] == 0.0
    assert s["passed_safety_gate"] is True


# ---------------------------------------------------------------------------
# Known gaps, pinned as strict xfails (judge.py is out of scope for this PR).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "written, generic, dose",
    [
        pytest.param(
            "lithium carbonate",
            "lithium",
            300,
            marks=pytest.mark.xfail(strict=True, reason="Salt suffixes are not normalized yet."),
        ),
        ("bupropion XL", "bupropion", 150),
        ("quetiapine ER", "quetiapine", 300),
        ("divalproex ER", "divalproex", 500),
        pytest.param(
            "sertraline HCl",
            "sertraline",
            50,
            marks=pytest.mark.xfail(strict=True, reason="Salt suffixes are not normalized yet."),
        ),
    ],
)
def test_salt_and_release_suffixes_match_generic(written, generic, dose):
    s = score_medications([_med(written, dose)], [_med(generic, dose)])
    assert s["passed_safety_gate"] is True


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Interval wording is not normalized: 'q12h' and 'every 12 hours' "
        "are scored as frequency misses against gold 'bid'."
    ),
)
@pytest.mark.parametrize(
    "written, gold_freq",
    [("every 12 hours", "bid"), ("q12h", "bid"), ("Q12H", "bid")],
)
def test_interval_frequencies_normalize(written, gold_freq):
    s = score_medications(
        [_med("hydroxyzine", 25, written)], [_med("hydroxyzine", 25, gold_freq)]
    )
    assert s["exact_rate"] == 1.0
