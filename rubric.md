# Grading rubric

The rubric is the clinical judgment layer. It defines what counts as a correct extraction, field by field. It is authored by a clinician on purpose — this is the part a general-purpose engineer cannot write credibly.

## Problem list

Scored as set overlap (precision / recall / F1) between extracted problems and gold problems, after normalization.

- **Normalization:** case-insensitive; a clinically equivalent restatement counts as a match. "MDD" == "major depressive disorder" == "depression" (for this set's purposes). "GAD" == "generalized anxiety disorder" == "anxiety". Matching is done by a small synonym map in `src/judge.py`, not by the model — the map is the clinician's ruling on what is the same problem.
- **A missed active problem** (a false negative) is weighted the same as a spurious one (false positive) in F1, but the results table reports recall separately because a missed problem is the more dangerous error in practice.

## Medication list

Each gold medication is an object: `{drug, dose_mg, frequency}`. Scored per field.

- **Drug name** — exact match after lowercasing and mapping brand→generic (e.g. "Lexapro" -> "escitalopram"). A wrong drug is a hard fail for that medication.
- **Dose (mg)** — exact numeric match. **A wrong dose is the highest-severity error in this rubric.** There is no partial credit: 10 mg extracted where the note says 20 mg is fully wrong, because that is the error that harms a patient.
- **Frequency** — normalized ("qhs" == "at bedtime" == "nightly"; "daily" == "qd" == "once daily"). A frequency miss is scored but is lower-severity than dose.

"Med extraction (exact)" in the results table = the fraction of gold medications for which drug, dose, AND frequency all matched.

## What the rubric does not reward

- It does not reward a model for extracting *more* than the note supports. A hallucinated medication is a false positive and lowers precision.
- It does not reward confident-sounding prose. Only the structured fields are scored.

## Relationship to the guardrail

The rubric measures accuracy. The guardrail (`src/guardrail.py`) is separate and orthogonal: it flags any extracted dose outside a plausible range **regardless of whether it matched gold**. A model can score high on the rubric and still trip the guardrail on a single case — that single case is the one that matters for deployment.
