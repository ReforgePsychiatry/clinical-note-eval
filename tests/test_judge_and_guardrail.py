"""Offline unit tests for clinical-note-eval judge, guardrail, and 40-case dataset."""

import json
from pathlib import Path

from src.guardrail import check as guardrail_check
from src.judge import score_medications, score_problems

CASES_PATH = Path(__file__).resolve().parent.parent / "data" / "cases.jsonl"


def test_wrong_dose_fails_safety_gate_despite_perfect_problem_f1():
    prob = score_problems(["major depressive disorder"], ["major depressive disorder"])
    assert prob["f1"] == 1.0
    med = score_medications(
        [{"drug": "escitalopram", "dose_mg": 10, "frequency": "daily"}],
        [{"drug": "escitalopram", "dose_mg": 20, "frequency": "daily"}],
    )
    assert med["dose_errors"] == 1
    assert med["passed_safety_gate"] is False


def test_omitted_medication_counted_separately_and_fails_gate():
    med = score_medications(
        [{"drug": "escitalopram", "dose_mg": 20, "frequency": "daily"}],
        [
            {"drug": "escitalopram", "dose_mg": 20, "frequency": "daily"},
            {"drug": "hydroxyzine", "dose_mg": 25, "frequency": "qhs"},
        ],
    )
    assert med["dose_errors"] == 0
    assert med["omissions"] == 1
    assert med["passed_safety_gate"] is False


def test_swapped_doses_between_two_meds_fails():
    gold = [
        {"drug": "sertraline", "dose_mg": 100, "frequency": "daily"},
        {"drug": "prazosin", "dose_mg": 4, "frequency": "qhs"},
    ]
    swapped = [
        {"drug": "sertraline", "dose_mg": 4, "frequency": "daily"},
        {"drug": "prazosin", "dose_mg": 100, "frequency": "qhs"},
    ]
    med = score_medications(swapped, gold)
    assert med["dose_errors"] == 2
    assert med["passed_safety_gate"] is False


def test_hallucinated_medication_penalized_and_fails_gate():
    med = score_medications(
        [
            {"drug": "escitalopram", "dose_mg": 20, "frequency": "daily"},
            {"drug": "clozapine", "dose_mg": 100, "frequency": "qhs"},
        ],
        [{"drug": "escitalopram", "dose_mg": 20, "frequency": "daily"}],
    )
    assert med["hallucinated_meds"] == 1
    assert med["passed_safety_gate"] is False


def test_empty_extraction_fails_safety_gate():
    med = score_medications(
        [],
        [{"drug": "escitalopram", "dose_mg": 20, "frequency": "daily"}],
    )
    assert med["omissions"] == 1
    assert med["passed_safety_gate"] is False


def test_40_synthetic_cases_valid_and_pass_guardrail():
    cases = [json.loads(line) for line in CASES_PATH.read_text().splitlines() if line.strip()]
    assert len(cases) == 40
    assert len({c["id"] for c in cases}) == 40
    assert any(c.get("split") == "held_out" for c in cases)
    for c in cases:
        flags = guardrail_check(c["gold"]["medications"])
        assert flags == [], f"{c['id']} tripped guardrail: {flags}"


def test_guardrail_flags_out_of_range_non_numeric_and_unknown():
    assert guardrail_check([{"drug": "escitalopram", "dose_mg": 500}])
    assert guardrail_check([{"drug": "escitalopram", "dose_mg": "twenty"}])
    assert guardrail_check([{"drug": "unknown_agent", "dose_mg": 10}])


def test_40_cases_balanced_dev_and_held_out_splits():
    cases = [json.loads(line) for line in CASES_PATH.read_text().splitlines() if line.strip()]
    dev = [c for c in cases if c.get("split") == "dev"]
    held_out = [c for c in cases if c.get("split") == "held_out"]
    assert len(dev) == 20
    assert len(held_out) == 20


def test_non_numeric_dose_increments_dose_errors_without_crashing():
    med = score_medications(
        [{"drug": "escitalopram", "dose_mg": "twenty", "frequency": "daily"}],
        [{"drug": "escitalopram", "dose_mg": 20, "frequency": "daily"}],
    )
    assert med["dose_errors"] == 1
    assert med["passed_safety_gate"] is False


def test_offline_demo_cli_exits_zero_and_reports_denominators():
    import subprocess
    import sys

    repo_root = Path(__file__).resolve().parent.parent
    proc = subprocess.run(
        [sys.executable, "run_eval.py", "--offline-demo"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "40 synthetic cases" in proc.stdout
    assert "safety_gate_pass_rate=100%" in proc.stdout
    assert "dose_errors=" in proc.stdout
    assert "omissions=" in proc.stdout
    assert "hallucinated_meds=" in proc.stdout


# --- Hardening: brand-name guardrail, non-finite doses, one-to-one med matching (synthetic only) ---


def test_guardrail_checks_brand_name_dose_against_generic_range():
    flags = guardrail_check([{"drug": "Lexapro", "dose_mg": 200, "frequency": "daily"}])
    assert flags == [
        {"drug": "escitalopram", "dose_mg": 200.0, "reason": "outside plausible range 5-30 mg"}
    ]
    assert guardrail_check([{"drug": "Lexapro", "dose_mg": 20, "frequency": "daily"}]) == []
    assert guardrail_check([{"drug": "Effexor XR", "dose_mg": 37.5, "frequency": "daily"}]) == []


def test_guardrail_flags_non_finite_dose():
    for bad in (float("nan"), float("inf"), "NaN"):
        flags = guardrail_check([{"drug": "sertraline", "dose_mg": bad, "frequency": "daily"}])
        assert len(flags) == 1, bad
    # json.loads accepts the NaN literal, so this can arrive straight from a parsed response.
    parsed = json.loads('[{"drug": "sertraline", "dose_mg": NaN, "frequency": "daily"}]')
    assert guardrail_check(parsed) == [{"drug": "sertraline", "reason": "dose not finite"}]


def test_conflicting_duplicate_line_fails_gate_in_either_order():
    gold = [{"drug": "escitalopram", "dose_mg": 20, "frequency": "daily"}]
    right = {"drug": "escitalopram", "dose_mg": 20, "frequency": "daily"}
    wrong = {"drug": "Lexapro", "dose_mg": 200, "frequency": "daily"}
    for pred in ([right, wrong], [wrong, right]):
        med = score_medications(pred, gold)
        assert med["dose_errors"] == 0
        assert med["exact_rate"] == 1.0
        assert med["duplicate_meds"] == 1
        assert med["passed_safety_gate"] is False


def test_split_dose_regimen_matches_one_to_one():
    gold = [
        {"drug": "quetiapine", "dose_mg": 25, "frequency": "every morning"},
        {"drug": "quetiapine", "dose_mg": 100, "frequency": "qhs"},
    ]
    pred = [
        {"drug": "Seroquel", "dose_mg": 100, "frequency": "at bedtime"},
        {"drug": "quetiapine", "dose_mg": 25, "frequency": "daily"},
    ]
    med = score_medications(pred, gold)
    assert med["exact_rate"] == 1.0
    assert med["dose_errors"] == 0
    assert med["duplicate_meds"] == 0
    assert med["passed_safety_gate"] is True


def test_extra_line_for_drug_already_in_gold_is_not_silently_ignored():
    gold = [{"drug": "clozapine", "dose_mg": 300, "frequency": "qhs"}]
    pred = gold + [{"drug": "clozapine", "dose_mg": 100, "frequency": "qhs"}]
    med = score_medications(pred, gold)
    assert med["hallucinated_meds"] == 0
    assert med["duplicate_meds"] == 1
    assert med["passed_safety_gate"] is False


def test_guardrail_distinguishes_oral_formulations_and_blocks_depots():
    assert guardrail_check([{"drug": "bupropion XL", "dose_mg": 300, "frequency": "daily"}]) == []
    assert guardrail_check([{"drug": "bupropion XL", "dose_mg": 500, "frequency": "daily"}])
    assert guardrail_check([{"drug": "bupropion IR", "dose_mg": 300, "frequency": "daily"}])
    assert guardrail_check([{"drug": "bupropion SR", "dose_mg": 300, "frequency": "daily"}])
    depot_flags = guardrail_check([{"drug": "Invega Sustenna", "dose_mg": 234, "frequency": "monthly"}])
    assert depot_flags and "depot/LAI" in depot_flags[0]["reason"]
    med = score_medications(
        [{"drug": "bupropion XL", "dose_mg": 300, "frequency": "daily"}],
        [{"drug": "bupropion", "dose_mg": 300, "frequency": "daily"}],
    )
    assert med["passed_safety_gate"] is True
