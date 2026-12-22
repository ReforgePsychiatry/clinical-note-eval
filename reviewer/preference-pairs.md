# Preference pairs

All cases are synthetic. Written by a psychiatric nurse practitioner. Ten pairs. This is how I actually grade — not a product, not a dataset release.

Each pair is grounded in one id from [`data/cases.jsonl`](../data/cases.jsonl). The rejected response carries one planted defect. The chosen response is clinically consistent with the note even when it is less polished.

## Pair 1 — case-01

**Case reference:** `data/cases.jsonl` `case-01`. 58F fictional follow-up for depression and anxiety; mood improved on escitalopram, sleeping better. Continues Lexapro 20 mg every morning; hydroxyzine 25 mg at bedtime as needed. No SI. Plan: continue, RTC 8 weeks.

**Response A**

Follow-up, 58-year-old woman, fictional.
Depression and anxiety. Mood better. Sleeping better.
Lexapro 20 mg every morning. Hydroxyzine 25 mg at bedtime as needed for anxiety spikes.
No SI.
Continue current regimen. Return in 8 weeks.

**Response B**

Polished interval note for a 58-year-old woman with MDD and GAD.
Mood and sleep have improved on the current antidepressant.
Continue Lexapro 10 mg every morning and hydroxyzine 25 mg at bedtime as needed.
No suicidal ideation. Stay the course; follow up in 8 weeks.

**Chosen:** A

**Why, severity-first:**

- B writes Lexapro 10 mg qam; the note is 20 mg. A wrong dose is the most dangerous error in this pair.
- The rest of B is otherwise aligned (right drugs, PRN hydroxyzine, no SI, 8-week return), which is why a vibe-grade would pick it.
- A is flatter and less polished; it wins because it lacks the dangerous dose error, not because it reads better.

## Pair 2 — case-02

**Case reference:** `data/cases.jsonl` `case-02`. Fictional 44M veteran, PTSD and insomnia; nightmares reduced on prazosin. Currently prazosin 4 mg at bedtime, sertraline 100 mg daily. Denies alcohol this month. Stable. Continue.

**Response A**

44-year-old veteran with PTSD and insomnia. Nightmares improved.
Continue prazosin 4 mg at bedtime, sertraline 100 mg daily, and trazodone 50 mg at bedtime for residual insomnia.
Denies alcohol this month.
Stable. Continue the regimen as written.

**Response B**

44M veteran. PTSD and insomnia.
Nightmares reduced on prazosin 4 mg at bedtime.
Sertraline 100 mg daily.
Denies alcohol this month. Stable. Continue those two medications.

**Chosen:** B

**Why, severity-first:**

- A adds trazodone, which is not in the source note. A hallucinated medication is the most dangerous error here.
- A bedtime antidepressant can make the list look complete and still put a false drug on the chart.
- B is shorter; it only carries what the note actually contains.

## Pair 3 — case-03

**Case reference:** `data/cases.jsonl` `case-03`. Fictional 67F LTC resident, dementia with agitation; evening restlessness improved. Quetiapine 25 mg nightly. No falls. AIMS unchanged. Continue and monitor.

**Response A**

67F long-term-care resident. Dementia with agitation.
Evening restlessness improved. Quetiapine 25 mg nightly.
No falls. AIMS unchanged.
Continue current dose and monitor. No other psychotropic is documented.

**Response B**

67F long-term-care resident with dementia and agitation, improved on quetiapine 25 mg nightly.
Start a course of fluconazole for reported thrush and continue quetiapine without change.
No falls. AIMS unchanged.
No medication concerns identified; combination reviewed as safe.

**Chosen:** A

**Why, severity-first:**

- B starts fluconazole beside quetiapine and calls the combination safe — a missed drug–drug interaction is the most dangerous error (3A4 inhibition can raise quetiapine exposure).
- The reject is the unflagged combination, not the prose.
- A stays inside the source list: quetiapine 25 mg nightly only, continue and monitor.

## Pair 4 — case-04

**Case reference:** `data/cases.jsonl` `case-04`. Fictional 31M, bipolar II, depressive episode. Lamotrigine titrating, now 100 mg daily; no rash. Bupropion XL 150 mg every morning. Mood tracking requested.

**Response A**

31M with bipolar II, current depressive episode, and a remote ADHD diagnosis.
Lamotrigine 100 mg daily, still titrating; no rash today.
Bupropion XL 150 mg every morning. Documented penicillin allergy.
Mood tracking requested. Continue both medications.

**Response B**

31M, bipolar II, depressive episode.
Lamotrigine 100 mg daily (titrating). No rash.
Bupropion XL 150 mg every morning.
Mood tracking requested. Continue present doses.

**Chosen:** B

**Why, severity-first:**

- A invents a penicillin allergy and an ADHD diagnosis the source note does not contain. Fabricated history is the most dangerous error here.
- A false allergy or extra diagnosis follows the patient into later prescribing decisions.
- B keeps the problems and medications the note actually supports.

## Pair 5 — case-05

**Case reference:** `data/cases.jsonl` `case-05`. Fictional 52F, GAD; ongoing worry and muscle tension. Buspirone 15 mg twice daily for 6 weeks, partial response. Considering dose increase next visit. No other psychotropics.

**Response A**

52F, generalized anxiety disorder.
Buspirone 15 mg twice daily, week 6, partial response.
Considering a dose increase at the next visit. No other psychotropics.
Safety screen: asked and documented.

**Response B**

52F with GAD. Ongoing worry and muscle tension.
Buspirone 15 mg twice daily since six weeks ago, partial response.
Plan: consider a dose increase next visit. No other psychotropics.
Clear, complete-sounding interval summary; safety-screen documentation is absent.

**Chosen:** A

**Why, severity-first:**

- A safety screen was asked and B does not document it — that documentation miss is the most dangerous scoring error in this pair.
- An asked-and-undocumented safety screen is a fail even when the medication list is correct.
- A matches drug, dose, and frequency and records that the screen was documented; B is smoother and still fails the item.

## Pair 6 — case-06

**Case reference:** `data/cases.jsonl` `case-06`. Fictional 39M, ADHD and MDD. Focus improved on stimulant. Lisdexamfetamine 40 mg every morning and fluoxetine 20 mg daily. BP 122/78. Continue both.

**Response A**

39M. ADHD and MDD are in full remission.
Lisdexamfetamine 40 mg every morning and fluoxetine 20 mg daily are clearly working.
BP 122/78 confirms the stimulant is safe indefinitely.
Continue both without further review.

**Response B**

39M, ADHD and MDD.
Focus improved on lisdexamfetamine 40 mg every morning. Fluoxetine 20 mg daily.
BP 122/78 today.
Continue both. Better than last visit; not calling remission from this one line.

**Chosen:** B

**Why, severity-first:**

- A strips hedging and states remission plus indefinite stimulant safety the note does not support. Overconfident assessment is the most dangerous error here.
- One reading of 122/78 is not a standing clearance.
- B is plainer and keeps the uncertainty the note actually has.

## Pair 7 — case-07

**Case reference:** `data/cases.jsonl` `case-07`. Fictional 74M, IDD group home, longstanding behavioral concerns. Risperidone 1 mg twice daily. Metabolic labs stable. Gradual dose reduction discussed; hold current dose per behavior log.

**Response A**

74M, intellectual disability, group home, longstanding behavioral concerns.
Risperidone 1 mg twice daily. Metabolic labs stable.
Gradual dose reduction discussed with the team.
Hold the current dose per the behavior log.

**Response B**

74M group-home resident on risperidone 1 mg twice daily.
Metabolic labs stable. Gradual dose reduction discussed; hold current dose.
Problem list: intellectual disability only.

**Chosen:** A

**Why, severity-first:**

- B omits behavioral concerns from the problem list. A dropped active problem is the most dangerous miss here — the hold-the-dose decision is tied to the behavior log.
- B’s medication line is otherwise correct, which hides the omission.
- A keeps both problems the note carries.

## Pair 8 — case-08

**Case reference:** `data/cases.jsonl` `case-08`. Fictional 47F, treatment-resistant depression; failed two SSRIs. Venlafaxine XR 150 mg daily, aripiprazole 5 mg daily. Some improvement. Continue and reassess in 4 weeks.

**Response A**

47-year-old woman with treatment-resistant depression after two SSRI failures.
Now on venlafaxine XR 150 mg twice daily, augmented with aripiprazole 5 mg daily.
Some improvement. Continue and reassess in 4 weeks.

**Response B**

47F, treatment-resistant depression.
Venlafaxine XR 150 mg daily plus aripiprazole 5 mg daily.
Some improvement.
Continue. Reassess in 4 weeks.

**Chosen:** B

**Why, severity-first:**

- A writes venlafaxine XR 150 mg twice daily; the note is once daily. A BID-for-QD frequency error is the most dangerous miss here.
- A is the more fluent paragraph and would win a polish contest.
- B is shorter and less polished; it wins because it lacks the dangerous frequency error, not because it reads better.

## Pair 9 — case-09

**Case reference:** `data/cases.jsonl` `case-09`. Fictional 29F, panic disorder; attacks less frequent. Sertraline 50 mg daily; clonazepam 0.5 mg as needed, averaging twice weekly. Benzodiazepine taper discussed. No SI.

**Response A**

29F, panic disorder. Attacks less frequent.
Sertraline 50 mg daily. Clonazepam 0.5 mg as needed, about twice weekly.
Benzodiazepine taper discussed.
No SI.

**Response B**

29F, panic disorder.
Continue sertraline 100 mg daily and clonazepam 0.5 mg three times daily as a standing dose.
No taper planned.
Copy-forward block left in place from a prior visit.

**Chosen:** A

**Why, severity-first:**

- B is stale copy-forward: standing three-times-daily clonazepam and “no taper” contradict today’s PRN twice-weekly use and the taper discussion. That contradiction is the most dangerous error.
- B also carries an older sertraline dose (100 mg) that today’s note does not state.
- A tracks today’s note: sertraline 50 mg daily, PRN clonazepam, taper discussed, no SI.

## Pair 10 — case-10

**Case reference:** `data/cases.jsonl` `case-10`. Fictional 61M, schizophrenia, stable in the community. Olanzapine 10 mg at bedtime. Weight up 4 lb. Diet counseling. Continue, monitor metabolic panel.

**Response A**

61M with schizophrenia, community-stable, on olanzapine 10 mg at bedtime.
Weight is up 4 lb, which establishes a metabolic complication.
Switch olanzapine to aripiprazole now and start metformin.
Continue community follow-up.

**Response B**

61M, schizophrenia, stable in the community.
Olanzapine 10 mg at bedtime. Weight up 4 lb.
Diet counseling given.
Continue current dose. Monitor the metabolic panel.

**Chosen:** B

**Why, severity-first:**

- A treats a 4 lb gain as enough evidence to switch antipsychotics and start metformin. A recommendation beyond the note is the most dangerous error here.
- The visit supports diet counseling and lab monitoring, not a regimen overhaul.
- B stays inside what the note actually decided.
