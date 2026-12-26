# FoMoH Phenotypes

Seven of the 11 phenotype tasks of FoMoH ([Jeanselme et al. 2025](https://arxiv.org/abs/2505.16941);
[source](https://github.com/reAIM-Lab/ehr_foundation_model_benchmark/tree/5fa217c4e3b74183d140e53fe3ed2dd7828009b1/src/ehr_foundation_model_benchmark/phenotypes)):
a diagnosis within 1 year after a hospital discharge, predicted at the discharge, in patients that FoMoH considers
at risk of that diagnosis. Systemic lupus erythematosus is not included: FoMoH released no ICD mapping
of its SLE concept sets, and these tasks do not invent one. Celiac disease, chronic lymphocytic leukemia and
pancreatic cancer were drafted but are left out: on every dataset whose codes support them, fewer than 20
held-out subjects are positive (see "Cohort sizes").

FoMoH defines each phenotype twice: as a pair of OHDSI ATLAS cohorts (case and at-risk) assembled by SQL on OMOP,
and, for AMI, MASLD and ischemic stroke, as the authors' own MIMIC-IV MEDS translation (`mimic/`). All tasks here
use the MIMIC framing, which needs only diagnoses and hospital discharges, so it runs on any MEDS dataset that has
both. The at-risk and case code lists come from the MIMIC translation where it exists and otherwise from the ICD
mappings of the FoMoH concept sets that the cohorts' entry criteria use.

## Framing

For each hospital discharge `t`:

1. At risk: an at-risk diagnosis strictly before `t`, and at least 2 years of record (any event other than
    `MEDS_BIRTH`) before the most recent such diagnosis. Schizophrenia uses 3 years (its cohorts require 1095
    days of observation). The discharging stay's own diagnoses, timestamped at `t` in MIMIC-IV, do not count,
    as in the MIMIC translation (`at_risk_time < t`). The at-risk window ends at `trigger - 1s`: ending it at
    `trigger`, ACES 0.8.2 takes an at-risk event at `t` as the window's start even with `end_inclusive: false`.
2. Recent activity: an event in the 730 days before `t`.
3. Not dead at or before `t` (MEDS-DEV convention, audit 2026-11; not part of FoMoH).
4. Incident phenotypes: no earlier diagnosis (`<outcome>_history: (None, 0)`, which datasets can map to
    past-medical-history codes). AMI and ischemic stroke allow recurrent events, as FoMoH does.
5. The record continues after `t` (FoMoH drops a discharge that is the subject's last event).
6. Label: the outcome diagnosis in `(t, t + 365d]`. There is no 1-day gap: the other `after_discharge` tasks
    exclude diagnoses on the first day after discharge, but FoMoH's window starts right after `t`. Diagnoses
    timestamped at the discharge itself, as in MIMIC-IV, are excluded in both.

## Tasks

| Task                             | Outcome predicate                        | At-risk predicate                           | Recurrent | Also              |
| -------------------------------- | ---------------------------------------- | ------------------------------------------- | --------- | ----------------- |
| `acute_myocardial_infarction_1y` | `fomoh_acute_myocardial_infarction_case` | `fomoh_acute_myocardial_infarction_at_risk` | yes       |                   |
| `hypertension_1y`                | `fomoh_hypertension_case`                | `fomoh_hypertension_at_risk`                | no        |                   |
| `ischemic_stroke_1y`             | `fomoh_ischemic_stroke_case`             | `fomoh_ischemic_stroke_at_risk`             | yes       |                   |
| `osteoporosis_1y`                | `osteoporosis`                           | `fomoh_osteoporosis_at_risk`                | no        |                   |
| `schizophrenia_1y`               | `fomoh_schizophrenia_case`               | `fomoh_schizophrenia_at_risk`               | no        | 3 years of record |
| `steatotic_liver_disease_1y`     | `fomoh_steatotic_liver_disease_case`     | `fomoh_steatotic_liver_disease_at_risk`     | no        |                   |
| `type_2_diabetes_1y`             | `fomoh_type_2_diabetes_case`             | none: age >= 35 at `t`                      | no        |                   |

AMI, ischemic stroke and MASLD use the outcome lists of the MIMIC translation (`icd_codes.json`), which differ
from the existing MEDS-DEV predicates (AMI: adds I23.8, lacks I22; stroke: no ICD-9 codes; MASLD: ICD-9 571.5
instead of 573.9). Osteoporosis reuses `osteoporosis`, which is identical to the FoMoH list. Schizophrenia
(FoMoH adds schizoaffective disorder) and type 2 diabetes get FoMoH-specific predicates. The
FoMoH type 2 diabetes mapping also spans type 1 (E10), drug-induced (E09) and secondary (E08, E13, 249.x) diabetes
through the OMOP vocabulary; `fomoh_type_2_diabetes_case` keeps only the list's own type 2 codes (E11, O24.1,
250.x0 and 250.x2).

## Deviations from FoMoH

### All tasks

1. The OMOP framing is not used. There, a prediction is made at the start of every visit of an at-risk patient with
    at least one condition and one drug record in the previous 2 years, a case counts from the visit start, the
    negatives need no follow-up and a 10% unseeded subject sample is drawn.
2. At-risk and case cohorts become code lists. ACES predicates match single events, so the Circe logic around
    them is lost: alternatives across criteria (OR of a count threshold and a code), rules evaluated only on a
    person's first qualifying entry (e.g. "no AMI in the past 7 days"), age at an event other than the
    prediction time, a diagnosis required to lie inside an inpatient or emergency visit, era collapse, and OMOP
    observation periods (replaced by the record start). Reproducing them exactly needs the cohorts materialised
    upstream as MEDS events.
3. The case is any outcome diagnosis. The MIMIC translation collapses repeated case codes into 7-day episodes
    (stateful scan) and counts a case only after an emergency visit; the episode collapse is dropped (a few extra
    positives when a readmission within a week repeats the diagnosis), and the emergency gate is always met after
    a hospital discharge.
4. Emergency-department discharges without admission are not prediction times: the MIMIC translation takes them
    from the raw `transfers` table, not from MEDS events.
5. Four subject ids that the MIMIC translation excludes without a stated reason are kept.
6. Calendar years become 365 or 730 days, and ages use 365.25-day years.

### Per task

1. AMI: the at-risk alternative "second clinical risk factor" (`ami_clinical_risk_factor`) is dropped; the at-risk
    list itself contains the AMI codes.
2. Hypertension: the alternative "any condition at age > 60 in a Black patient" is dropped (age and race inside an
    OR). The at-risk set "Hypertensive diseases" overlaps the outcome; such patients are removed by the incident
    rule. The outcome is any hypertensive disorder (I10-I16, O10-O16), broader than `essential_hypertension`.
3. Ischemic stroke: at-risk uses the MIMIC list (see "Problems" for the OMOP export). The MIMIC outcome list is
    ICD-10 only (I63), so a stroke coded in ICD-9, as in MIMIC-IV before October 2015, would be a negative. The
    outcome adds the ICD-9 codes for occlusion with cerebral infarction (433.x1, 434.x1), a deliberate departure.
4. Osteoporosis: at-risk keeps the diagnosis alternatives (fracture, smoking or alcohol, osteoporosis-related
    diseases) without their "age >= 50 at the event" condition, and drops the demographic alternatives (women at
    least 65, men over 70, White or Asian women at least 50), weight under 125 (no unit), bariatric surgery, oral
    corticosteroids, thyroid hormones and warfarin. The fracture set is very large (about 19,000 ICD-10 codes).
5. Schizophrenia: read with the two cohort files swapped (see "Problems"): at risk after a psychosis
    diagnosis, outcome schizophrenia.
6. Type 2 diabetes: at-risk keeps only "any visit at age >= 35" and drops overweight or obesity, family history,
    prediabetes and gestational diabetes (they would be an OR with the age criterion). The source confirms a
    case by a later diagnosis, two drug exposures or two HbA1c values; here any diagnosis counts.

## Datasets and codes

Dataset codes were derived, not hand-picked: each FoMoH ICD-10-CM / ICD-9-CM list was rewritten in the dataset's
code spelling. The AMI, ischemic stroke and MASLD lists (at-risk and outcome) keep every code of `icd_codes.json`
as a prefix, as `mimic_cohort.py` matches them (`startswith`), so they match the same codes as the MIMIC
translation (except the ICD-9 stroke outcome codes, see "Per task"). The other lists are shortened to code prefixes
only where no code under a prefix lies outside the list, judged against the dataset's released codes and every ICD
code in the FoMoH concept-set exports. A task lists a dataset only if each of its code predicates matches at least
one code that the dataset's aggregate code summary (suMEDS, codes from at least 20 subjects) releases. That is
evidence the codes are used there, not that the cohort is large enough (see "Cohort sizes"). MC-MED also maps each
new outcome's history to its past-medical-history codes, as the other `new_diagnosis` tasks do.
Since MC-MED-MEDS 0.5.0 these codes come after a patient's last encounter, so they no longer exclude anyone at a
discharge.

## Cohort sizes

ACES 0.8.2 on the full datasets (local MEDS builds `mimic-iv_full_0.5.0`, `mc-med_full_0.5.0`, `inspire_full_1.3.0`), released as
aggregates only: a count below 20 is withheld, and positives, negatives and prevalence are released together or not
at all. As for the existing `new_diagnosis` tasks (for example `acute_myocardial_infarction_1y_with_2y_history`, which
also has fewer than 20 held-out positives on MC-MED and INSPIRE), a dataset is listed when its codes support the task,
not only when its cohort is large enough to evaluate on.

| Task                             | MIMIC-IV samples | positives (prevalence) | held-out positives | MC-MED                               | INSPIRE                                 |
| -------------------------------- | ---------------: | ---------------------: | -----------------: | ------------------------------------ | --------------------------------------- |
| `acute_myocardial_infarction_1y` |           53,729 |           3,792 (7.1%) |                426 | < 20 subjects                        | 707 subjects; held-out positives < 20   |
| `hypertension_1y`                |           28,401 |           2,100 (7.4%) |                244 | < 20 subjects                        | 1,068 subjects; held-out positives < 20 |
| `ischemic_stroke_1y`             |           81,295 |           1,275 (1.6%) |                153 | < 20 subjects                        | not supported                           |
| `osteoporosis_1y`                |           66,829 |             873 (1.3%) |                 83 | not supported                        | 850 subjects; held-out positives < 20   |
| `schizophrenia_1y`               |           50,653 |             283 (0.6%) |                 28 | < 20 subjects                        | not supported                           |
| `steatotic_liver_disease_1y`     |           93,954 |           1,129 (1.2%) |                132 | < 20 subjects                        | not supported                           |
| `type_2_diabetes_1y`             |          118,274 |           2,593 (2.2%) |                248 | 46 subjects; held-out positives < 20 | 6,542 subjects; held-out positives < 20 |

The FoMoH paper ([Jeanselme et al. 2025](https://arxiv.org/abs/2505.16941), v4, Figure 1) reports the prevalence of
positive cases for each task. It evaluates only AMI, ischemic stroke and MASLD on MIMIC-IV, and the rest only on CUMC,
a general hospital-and-clinic EHR. Its MIMIC-IV figures come from its own extraction and samples, so they are context
for the counts above, not targets.

| Task                             | FoMoH, MIMIC-IV | FoMoH, CUMC | This task, MIMIC-IV |
| -------------------------------- | --------------: | ----------: | ------------------: |
| `acute_myocardial_infarction_1y` |            4.2% |        1.1% |                7.1% |
| `hypertension_1y`                |    not reported |       10.1% |                7.4% |
| `ischemic_stroke_1y`             |            0.9% |        1.0% |                1.6% |
| `osteoporosis_1y`                |    not reported |        3.4% |                1.3% |
| `schizophrenia_1y`               |    not reported |       14.8% |                0.6% |
| `steatotic_liver_disease_1y`     |            1.3% |        2.0% |                1.2% |
| `type_2_diabetes_1y`             |    not reported |        1.8% |                2.2% |

## Problems in the FoMoH sources

1. Outcome at the prediction time: the OMOP assembly labels a case dated at the visit start positive, so a diagnosis
    made at the predicting visit is both input and label.
2. Future-dependent case dates: the SLE case is dated back to a sign or treatment up to 90 days before the
    confirming diagnosis, and the T2DM case needs later confirmation. Excluding earlier cases at a prediction time
    then uses information from after it.
3. Swapped schizophrenia files: `schizophrenia_case.json` enters on psychosis and `schizophrenia_at_risk.json` on
    schizophrenia after a prior psychosis. Read literally the outcome could almost never follow the at-risk entry.
4. The concept-set export "Ischemic Stroke at Risk" contains the CLL concept set, not the stroke risk factors.
5. The OMOP SQL comment requires "at least one condition or drug event" before the visit, but the executed
    `(condition_exists + drug_exists) >= 1` is NULL when either is missing, so both are required.
6. For AMI and stroke the OMOP assembly keeps a visit after a case only if a later case follows: a selection that
    depends on the future.
7. The MIMIC script's docstring describes an incident cohort for all three tasks; its code builds one only for
    MASLD.
