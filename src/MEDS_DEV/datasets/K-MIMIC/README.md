# Synthetic K-MIMIC (SYN-ICU)

## Description

Synthetic K-MIMIC (SYN-ICU) is a synthetic intensive care dataset published by the Korea Health Data
Platform (KHDP). It was generated from the real-world ICU records of Seoul National University Hospital and
follows the MIMIC-IV table layout: patients, admissions, transfers, ICU stays, diagnoses (KCD) and
procedures, laboratory results, medication administrations, and ICU chart, input, output and procedure
events.[1] The release holds 1,328 subjects, each with one hospital admission and one ICU stay.

## Access Requirements

- **Access Policy**: Distributed by KHDP to registered users whose data application is approved.[1]
- **Download**: KHDP has no download API. Download the release (15 `.xlsx` workbooks, `syn_patients.xlsx`
    and so on) by hand and pass the directory holding them as `raw_input_dir`.

## Supported Tasks

Every task was extracted with `meds-dev-task dataset=K-MIMIC` on the full SYN-ICU release. K-MIMIC is listed
on a task when the task yields at least 10 positive and 10 negative labels (a provisional cut-off, for now),
and the label is not an artefact of the release's data-quality issues (see [Data quality](#data-quality)).
Counts from 10 to 19 are shown as 10–19 and counts below 10 as \<10; where the positives are 10–19, the
negatives are left out so that the positives cannot be recovered from the sample count. It is listed on these
36 tasks:

| Task                                                                         | Samples | Subjects | Positives | Negatives |
| ---------------------------------------------------------------------------- | ------: | -------: | --------: | --------: |
| `abnormal_lab/blood_chemistry/elevated_creatinine/first_24h`                 |     204 |      204 |        67 |       137 |
| `abnormal_lab/blood_chemistry/elevated_creatinine/until_discharge_after_24h` |     673 |      673 |       118 |       555 |
| `abnormal_lab/blood_chemistry/hyponatremia/first_24h`                        |     250 |      250 |     10–19 |           |
| `abnormal_lab/blood_chemistry/hyponatremia/next_result_mild_or_worse`        |    2860 |     1171 |       175 |      2685 |
| `abnormal_lab/blood_chemistry/hyponatremia/until_discharge_after_24h`        |     905 |      905 |        27 |       878 |
| `abnormal_lab/blood_chemistry/metabolic_acidosis/first_24h`                  |     191 |      191 |        81 |       110 |
| `abnormal_lab/cbc/anemia/next_result_mild_or_worse`                          |    2467 |     1093 |      2079 |       388 |
| `abnormal_lab/cbc/anemia/next_result_moderate_or_worse`                      |    2467 |     1093 |      1636 |       831 |
| `abnormal_lab/cbc/anemia/next_result_severe`                                 |    2467 |     1093 |        34 |      2433 |
| `abnormal_lab/cbc/anemia/until_discharge_after_24h`                          |     423 |      423 |       229 |       194 |
| `abnormal_lab/cbc/leukocytosis/first_24h`                                    |     204 |      204 |        85 |       119 |
| `abnormal_lab/cbc/leukocytosis/until_discharge_after_24h`                    |     632 |      632 |       141 |       491 |
| `abnormal_lab/cbc/thrombocytopenia/first_24h`                                |     194 |      194 |        83 |       111 |
| `abnormal_lab/cbc/thrombocytopenia/next_result_mild_or_worse`                |    2634 |     1099 |      1378 |      1256 |
| `abnormal_lab/cbc/thrombocytopenia/next_result_moderate_or_worse`            |    2634 |     1099 |       537 |      2097 |
| `abnormal_lab/cbc/thrombocytopenia/next_result_severe`                       |    2634 |     1099 |        97 |      2537 |
| `abnormal_lab/cbc/thrombocytopenia/until_discharge_after_24h`                |     651 |      651 |       141 |       510 |
| `abnormal_lab/vital/hypotension/first_24h`                                   |     421 |      421 |     10–19 |           |
| `icu_transfer/next_24h/first_24h`                                            |     214 |      214 |       156 |        58 |
| `length_of_stay/hospital/shorter_than_48h_after_24h`                         |     949 |      949 |       400 |       549 |
| `length_of_stay/hospital/shorter_than_7d_after_24h`                          |     949 |      949 |       924 |        25 |
| `length_of_stay/icu/discharge_in_2h_to_24h_hourly`                           |   32758 |     1328 |     20131 |     12627 |
| `length_of_stay/icu/shorter_than_3d_after_24h`                               |     522 |      522 |       456 |        66 |
| `mortality/decompensation/icu_hourly_24h`                                    |   35419 |     1328 |      1146 |     34273 |
| `mortality/fixed_horizon/1d_after_first_24h_of_icu`                          |    1308 |     1308 |        44 |      1264 |
| `mortality/fixed_horizon/2d_after_first_24h_of_icu`                          |    1308 |     1308 |        66 |      1242 |
| `mortality/fixed_horizon/3d_after_first_24h_of_icu`                          |    1308 |     1308 |        80 |      1228 |
| `mortality/fixed_horizon/7d_after_first_24h_of_icu`                          |    1308 |     1308 |        91 |      1217 |
| `mortality/in_hospital/first_12h_of_icu`                                     |    1105 |     1105 |       102 |      1003 |
| `mortality/in_hospital/first_24h`                                            |     949 |      949 |       102 |       847 |
| `mortality/in_hospital/first_24h_of_icu`                                     |     765 |      765 |        91 |       674 |
| `mortality/in_hospital/first_48h`                                            |     546 |      546 |        70 |       476 |
| `mortality/in_hospital/first_48h_of_icu`                                     |     378 |      378 |        47 |       331 |
| `mortality/in_hospital/first_72h_of_icu`                                     |     187 |      187 |        25 |       162 |
| `mortality/next_24h/first_24h`                                               |     949 |      949 |        32 |       917 |
| `phenotyping/hospital_stay/heart_failure`                                    |    1328 |     1328 |       102 |      1226 |

Two of these have a caveat: the 34 positives of `anemia/next_result_severe` come from 10–19 subjects,
and about a fifth of the positives of `thrombocytopenia/next_result_severe` are platelet counts of 0.

The predicates also define everything 48 other tasks need, and they extract, but K-MIMIC is not listed on
them:

- **Fewer than 10 positives:** `abnormal_lab/blood_chemistry/hyponatremia/next_result_moderate_or_worse`
    and `next_result_severe`, and the three `hyperkalemia/next_result_*` tasks.
- **Fewer than 10 positives, from the death timing:** the five `mortality/in_icu/*` tasks. 82 of the 88
    death times fall after the ICU discharge, so almost no death is inside the ICU stay.
- **Fewer than 10 negatives:** `abnormal_lab/cbc/anemia/first_24h`,
    `icu_transfer/in_hospital/first_24h` (every subject has an ICU stay) and
    `length_of_stay/hospital/discharge_within_7d_after_48h`.
- **Artefactual positives:** the three `hypoglycemia/next_result_*` tasks have 25–26 positives, but they
    come from fewer than 10 subjects and are all below 20 mg/dL, a range typical of glucose values in mmol/L.
    They look like results recorded in the wrong unit.
- **No deaths after discharge:** `mortality/fixed_horizon/{28d,90d,365d}_after_first_24h_of_icu` would
    only count in-hospital deaths, so their labels equal the 7-day horizon's. Other datasets without follow-up
    after discharge (eICU, HIRID, CDSL, PICdb, MC-MED) are not listed on them either.
    `mortality/post_discharge/32d` and `new_diagnosis/after_discharge_30d_blackout/all_cause_mortality_365d`
    have no positives.
- **Nothing after the single stay:** every subject has one hospital admission and one ICU stay, and
    diagnoses are timed at its discharge, so no label after that discharge can be positive. This covers the
    seven definable `readmission/*` tasks (all but the COPD-stay and CT angiography ones),
    `new_diagnosis/after_discharge/essential_hypertension_1y`, the nine
    `new_diagnosis/after_discharge_30d_blackout/*` disease tasks with a definable disease,
    `new_diagnosis/sliding_monthly/end_stage_renal_disease`, and eight `disease_progression/*` tasks
    (aortic stenosis, heart failure and liver cancer mortality; chronic ischemic heart disease to heart
    failure; heart failure to acute kidney failure; hypertension to atrial fibrillation, chronic kidney disease
    stage 3 and heart failure).
- **Diagnosis after the ICU stay:** `phenotyping/icu_stay/acute_kidney_failure` has no positives, because
    the diagnoses are timed at the hospital discharge, after the ICU discharge.

The other 177 tasks need a predicate K-MIMIC does not define. 176 need one it cannot define: a diagnosis
outside the release's 17 diagnosis codes (among them six of the seven
`new_diagnosis/after_discharge/fomoh/*` tasks, whose outcome codes are all outside them), or a CT pulmonary
angiography (the INSPECT tasks). The FoMoH `hypertension_1y` outcome and at-risk lists do match some of the
17 codes, but the task needs an at-risk diagnosis before a discharge and the outcome after it, which the
single stay, with its diagnoses timed at the discharge, cannot give; its predicates are left undefined.

K-MIMIC has no public demo, so the integration tests do not exercise these pairs.

## MEDS Transformation

[`K-MIMIC-MEDS`](https://github.com/rvandewater/K_MIMIC_MEDS) is a config-only
[MEDS-Extract](https://github.com/mmcdermott/MEDS_extract) 0.8 pipeline, registered as `spec=K-MIMIC`, with
one registered pre-stage that stages the release's Excel workbooks as parquet.[2] It supersedes the first
MEDS conversion of this dataset, [K-MIMIC-MEDS by Choi et al.](https://github.com/ji-ch01/K-MIMIC-MEDS),
a standalone pandas pipeline.[3] Its codes follow MIMIC-IV-MEDS:

- **Admissions and ICU stays:** `HOSPITAL_ADMISSION//…`, `HOSPITAL_DISCHARGE//…`, `ICU_ADMISSION//…`
    and `ICU_DISCHARGE//…`.
- **Birth and death** are `MEDS_BIRTH` (year only, from `anchor_year - anchor_age`) and `MEDS_DEATH`
    (the in-hospital death time). The tasks' default `birth` predicate applies. `death` is overridden to
    also match a discharge to death (`HOSPITAL_DISCHARGE//Died`), so that admissions flagged as deaths without
    a death time are not counted as survivors (see below).
- **Labs** are `LAB//RESULT//<itemid>//<unit>`, timed at `storetime`. The predicates' item ids were chosen
    from the release's lab dictionary and checked against each item's unit and value distribution. Every unit
    equals the task's threshold unit, except glucose (mg/dL), whose EHRSHOT cut-offs are converted from
    mmol/L. `bicarbonate` combines serum total CO2 and blood-gas HCO3.
- **Vital signs** are `ICU_CHART//<itemid>//<unit>`. `map` combines the two monitor channels that chart a
    mean arterial pressure in mmHg.
- **Diagnoses** are undotted KCD-8 codes (the Korean ICD-10), `DIAGNOSIS//KCD8//<code>`, timed at hospital
    discharge rather than as static codes, so they cannot leak into earlier prediction times. The release
    keeps only 17 diagnosis codes and pools the rest as `DIAGNOSIS//KCD8//Others`. The disease predicates
    reuse MIMIC-IV's ICD-10-CM roots, spelled as KCD-8 codes; only the groups that match one of the 17 codes
    are defined. KCD-8 has no N18.6, so `end_stage_renal_disease` also matches N18.5 (stage 5), which
    includes end-stage disease in WHO ICD-10.

### Data quality

The synthetic release has timing inconsistencies, which K-MIMIC-MEDS keeps as recorded:

- 11–19% of chart, lab, medication, fluid and procedure events fall after the hospital discharge time.
- Every deceased subject has events after death.
- 26 admissions are flagged as in-hospital deaths but have no death time; they carry no `MEDS_DEATH`.
    23 of them are discharged as died, which the `death` predicate counts as a death at the discharge.
- 82 of the 88 death times fall after the ICU discharge (all before the hospital discharge), so almost no
    death falls inside the ICU stay.

The admission, discharge and death times are consistent with each other: every ICU stay lies within its
hospital stay, and every death time precedes the hospital discharge. So the mortality, length-of-stay and
ICU-transfer labels do not depend on the misplaced events. The abnormal-lab tasks label from windows that
end at the discharge, so their labels come from measurements before discharge; the `next_result` tasks label
each result by its own value. The ETL's README documents the issues in full, with the measured rates.[2]

## Sources

1. [Synthetic K-MIMIC (SYN-ICU) on KHDP](https://khdp.net/database/data-search-detail/SYN-ICU)
2. [K-MIMIC-MEDS ETL](https://github.com/rvandewater/K_MIMIC_MEDS)
3. Choi et al., [K-MIMIC-MEDS](https://github.com/ji-ch01/K-MIMIC-MEDS), the first MEDS conversion of
    Synthetic K-MIMIC
