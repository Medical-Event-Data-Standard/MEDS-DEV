# Delphi Diseases, First Diagnosis Within 1 Year of Discharge

One task per disease (ICD-10 three-character category) for which Shmatko et al. (2025), _Learning the natural
history of human disease with generative transformers_ (Delphi), report how well its rate is predicted. Each task
asks, at a hospital discharge, whether the disease is recorded for the first time more than 1 day and at most 365
days later. The tasks are written as one template: `template.yml` is the ACES configuration, `table.yml` has one line
per disease, and the task of `B27` is `new_diagnosis/after_discharge/delphi_1y/b27`.

## What differs from the source

- Delphi models the rate of the next disease event from any point in life and states no horizon. The 1-year window
    and the discharge as index event are choices of MEDS-DEV, as in the other `new_diagnosis/after_discharge` tasks.
- Delphi uses UK Biobank and Danish registries, coded in WHO ICD-10. Here the category is matched in the coding
    system of each dataset: ICD-10-CM as is, ICD-9-CM through the CMS 2018 General Equivalence Mapping (a code is used
    only if all its ICD-10-CM targets lie in the category), SNOMED through the OMOP vocabulary. `A97`, `K07` and `K10`
    are not in ICD-10-CM and use the ICD-10-CM categories of the same diseases. No human reviewed the code lists.
- Diseases of the female or male genital organs are predicted only for patients recorded with that sex (`sex` in
    `table.yml`). Otherwise a model could score well by telling women from men.
- A patient who dies, is treated elsewhere or whose record ends in the window is labelled negative.
- An ICD-9-CM code whose targets span several categories does not show which of the diseases was recorded. It
    never counts as the outcome, but it does count as an earlier record of each of them (`icd9cm_history`). So "new"
    is strict, and on ICD-9-CM data an outcome recorded only with such a code is missed.
- ICD codes for the disease in the past (`Z87.11`, personal history of peptic ulcer) also count as an earlier record,
    never as the outcome (`icd10cm_past`, and `V` codes in `icd9cm_history`). 15 diseases of the tasks have one.
    Delphi itself does not use them. Rows with a status do not list them yet.

## Which diseases are here

Left out: diseases that an existing MEDS-DEV task already covers, or whose codes are nearly the same as such a
task's; pregnancy and childbirth (`O`), perinatal conditions (`P`) and congenital malformations (`Q`), which are not
new diseases after a discharge; and categories without a counterpart of their own in ICD-10-CM. Delphi has no
endpoints for symptoms (`R`), injuries (`S`, `T`), external causes (`V` to `Y`) or contacts with health services
(`Z`).

A disease is a task only if at least two datasets have 10 or more positives and 10 or more negatives in every split,
and if its category is a condition and not a remainder. Remainder categories that meet the rule have the status `VAGUE`
and keep their datasets: "Other ...", "Unspecified ...", "... in diseases classified elsewhere", "Postprocedural ..."
and the like, by their WHO name. Their labels follow coding habits more than one disease. A category with such a name is
still a task if it is in practice one recognisable condition or a coherent group, such as `D64` (anaemia), `I49`
(cardiac arrhythmias), `K59` (mostly constipation) or `N39` (mostly urinary tract infection). Claude made this choice
from the names and codes; no clinician reviewed it. The line `activate: [VAGUE]` in `table.yml` turns the remainder
categories into tasks too. The others stay in the table with a status and no
dataset: `ONE_DATASET`, `TOO_FEW` (every dataset has too few
positives) or `NO_DATA` (no code of the disease in the released code list of any dataset checked, which leaves out
codes with few patients). They are not registered, tested or published, but
`meds-dev-task` runs them on request, with your own predicates file. To add a dataset, add its code rules to its
`predicates.yaml`, count the labels of every row on it, and update the table.

Checked: MIMIC-IV, NWICU, INSPECT-OMOP, EHRShot-OMOP, MOVER, MIMIC-III-CareVue, ALOTT, INSPIRE and HCB-WDD. Two of
them are never listed. INSPIRE: all its patients had surgery, and its diagnoses often name the reason for the index
operation, coded at the follow-up visit, which has to be checked per disease. HCB-WDD: it has about one diagnosis per
episode and the admissions of a single year, so earlier disease is mostly unrecorded and the window is never fully
observed. Not checked: datasets with one stay per patient, without
diagnosis codes, or without a usable history (MC-MED).

## Dataset notes

- On MIMIC-IV, NWICU, MOVER, MIMIC-III-CareVue and ALOTT, diagnoses are timed at the discharge of the stay that
    carries them, so a positive is a later stay that ends in the window. INSPECT-OMOP and EHRShot-OMOP also hold
    outpatient records, so a positive is the first record anywhere in the health system.
- `died_by_discharge` also matches the in-hospital death disposition on MIMIC-IV, NWICU and MIMIC-III-CareVue, whose
    `MEDS_DEATH` can fall after the discharge.
- `index_discharge` on EHRShot-OMOP is the end of an inpatient visit with a discharge summary at the same time, because
    most `hospital_discharge` events there are not discharges.
