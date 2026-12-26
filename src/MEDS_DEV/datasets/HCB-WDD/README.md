# Hospital Clinic Barcelona Ward Deterioration Dataset (HCB-WDD)

## Description

HCB-WDD holds the general-ward stays of adults admitted to Hospital Clinic de Barcelona, Spain, in 2022: 22,146
ward stays in 22,056 hospital episodes of 17,457 patients. It has demographics, vital signs, laboratory
results, diagnoses and outcomes, and was built to predict unplanned ICU transfer and in-hospital death.[1]
MEDS-DEV uses release 1.0.

## Access Requirements

Taken from [PhysioNet](https://physionet.org/content/barcelona-ward-deterioration/1.0/):

- **Access Policy**: Credentialed access
- **License (for files)**: PhysioNet Credentialed Health Data License Version 1.5.0
- **Data Use Agreement**: PhysioNet Credentialed Health Data Use Agreement Version 1.5.0
- **Required training**: CITI Data or Specimens Only Research

The ETL downloads the source files from PhysioNet. Set `DATASET_DOWNLOAD_USERNAME` and
`DATASET_DOWNLOAD_PASSWORD` to the credentials of an account with access before running it.

## Supported Tasks

35 tasks, each with at least 10 positive and 10 negative labels in every split (`train`, `tuning`, `held_out`) on
a full HCB-WDD build of release 1.0, extracted with ACES 0.8.2.

Without a caveat beyond the general ones below (5):

- **length_of_stay** (3): `hospital/discharge_within_7d_after_48h`, `hospital/shorter_than_48h_after_24h`,
    `hospital/shorter_than_7d_after_24h`. A death in hospital has a `HOSPITAL_DISCHARGE` too, so it counts as a discharge.
- **mortality** (2): `in_hospital/first_24h`, `in_hospital/first_48h`

With a caveat (30):

- **abnormal_lab, blood tests** (25): `first_24h` for `elevated_creatinine`, `hyponatremia`, `metabolic_acidosis`,
    `anemia`, `leukocytosis` and `thrombocytopenia`; `until_discharge_after_24h` for the same except
    `metabolic_acidosis`; and `next_result_*` for `hyponatremia`, `hypoglycemia`, `anemia` and
    `thrombocytopenia` (all three levels) and `hyperkalemia` (mild and moderate). Lab times are probably when the
    sample was taken, so an input window can hold results that were not yet known.
    `metabolic_acidosis` rests on blood gases only, as no serum total CO2 is reported, so it covers the patients
    ill enough to have one. It cannot exclude an ICU discharge within 48 h either, as there is no such event.
- **abnormal_lab/vital** (1): `hypotension/first_24h`. Mean arterial pressure is charted for about 38% of patients,
    against nearly all for systolic and diastolic pressure. Its unit is inferred. `held_out` has 21 positives.
- **mortality** (2): `post_discharge/32d` and `new_diagnosis/after_discharge_30d_blackout/all_cause_mortality_365d`.
    The source of the deaths and the end of their follow-up are not documented. Deaths are recorded at a steady rate for
    well over a year after the last discharge, which supports both windows but does not prove completeness.
    `post_discharge/32d` has 22 positives in `held_out`.
- **readmission** (2): `hospital/30d`, `hospital_or_death/30d`. The release holds admissions of 2022 only,
    so a readmission in 2023 is missing and its discharge is labelled negative. Dates are shifted, so these discharges
    cannot be identified. Only readmissions with a general-ward stay are seen, and planned ones count.

Not supported:

- **Too few events.** `icu_transfer/*`: there are 107 ICU transfers in all, and the tuning split has fewer than 10
    patients with one, so it cannot reach 10 positives. The same limit rules out `readmission/hospital/30d_after_*`
    (fewer than 10 readmitted patients with the diagnosis in at least one split), `new_diagnosis/after_admission/pulmonary_embolism_90d`
    (every recorded embolism was also present on admission) and `disease_progression/liver_cancer_mortality_365d`.
    `mortality/next_24h/first_24h`, `disease_progression/covid_19_mortality_60d` and
    `hyperkalemia/next_result_severe` are definable but probably too rare; they were not extracted.
- **No ICU data.** ICU stays are not released and there is no ICU discharge: `length_of_stay/icu`, `mortality/in_icu`,
    `mortality/decompensation`, `mortality/in_hospital/*_of_icu`, `mortality/fixed_horizon/*_of_icu`, `readmission/icu`.
- **First-ever diagnoses.** `new_diagnosis/after_discharge*` (except all-cause mortality), `new_diagnosis/sliding_monthly` and the
    `disease_progression` tasks with a diagnosis as outcome: there is about one diagnosis per episode, so earlier disease is mostly
    unrecorded, and the admissions span a single year, so windows of a year or more are never fully observed.
- **Mortality beyond a year** (`disease_progression/*_mortality_730d` and longer): the follow-up is not known to last that long.
- **No surgery, procedures or CT angiography:** all `*_first_surgery`, `*_ctpa` and `new_diagnosis/after_ctpa` tasks.

HCB-WDD has no demo, so the integration tests do not exercise these pairs.

## MEDS Transformation

[`HCB-WDD-MEDS`](https://github.com/rvandewater/HCB_WDD_MEDS) 0.2.0 is a configuration-only
[MEDS-Extract](https://github.com/mmcdermott/MEDS_extract) pipeline, registered as `spec=HCB-WDD` for
`meds-extract-run`. There is no public demo, so only `build_full` is provided.[2] Notable properties:

- **Deaths have a date only.** `MEDS_DEATH` is at the hospital discharge for a death on the discharge date and at 23:59:59
    of its date otherwise. For 45 patients events follow the death, as the source dates it before the discharge.
- **Diagnoses are stamped at the hospital discharge**, also those present on admission.
- **`MEDS_BIRTH` is an estimate.** The release only has an age band per admission. The birth is the first admission minus
    the middle of a 10-year band (`60-69` gives 65 years), or minus 90.5 years for `90+`. The 1,959 patients with a wider
    or suppressed band have none. All patients are adults, so the tasks' adult filter excludes no one either way. The
    birth is the first event of a record, decades before the first admission.
- **`ICU_ADMISSION`** is the end of a ward stay that led to an unplanned ICU transfer. ICU care before the first ward
    stay is not visible.
- **Labs** are `LAB//<local item>`, with the unit in `metadata/codes.parquet`. Hemoglobin of the blood count is in
    g/L. Results reported as text, such as `<5`, have no numeric value and are not counted.
- **Dates are shifted** per patient; intervals are kept.

## Sources

1. [HCB-WDD v1.0 on PhysioNet](https://physionet.org/content/barcelona-ward-deterioration/1.0/)
2. [HCB-WDD-MEDS ETL](https://github.com/rvandewater/HCB_WDD_MEDS)
