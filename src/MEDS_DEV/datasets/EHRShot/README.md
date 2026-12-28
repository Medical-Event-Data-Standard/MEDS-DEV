# EHRSHOT

## Description

A benchmark dataset of de-identified structured electronic health record data from Stanford Medicine containing longitudinal health records for 6,739 patients with 41.6 million coded clinical observations and 921,499 visits, designed for few-shot evaluation of foundation models on EHR data.[1][2]

## Access Requirements

Taken from [Stanford Shah Lab website](https://shahlab.stanford.edu/doku.php?id=ehrshot_license):

- **Access Policy**: Sign the EHRSHOT Credentialed Health Data License and Data Use Agreement[3][4]
- **License (for files)**: EHRSHOT Credentialed Health Data License Version 1.0 (modeled after Physionet Version 1.5.0)[3]
- **Data Use Agreement**: Agreement requires verified institutional affiliation and commitment to use data solely for lawful scientific research[5][3]
- **Required training**: Valid CITI training certification in human research subject protection and HIPAA regulations[4][3]
- **License Term**: 3 years from account creation date[3]
- **Code Sharing**: Agreement to contribute code associated with publications to open research repository[3]

## Supported Tasks

`EHRShot` supports 29 tasks. A task lists this dataset when every split (`train`, `tuning`, `held_out`) of its ACES
0.8.2 cohort has at least 10 positive and 10 negative labels (the rule of #419, as for
[`EHRShot-OMOP`](../EHRShot-OMOP/README.md)):

- the 15 lab tasks in the table below;
- 9 `disease_progression` tasks: `hypertension_to_{atrial_fibrillation,chronic_kidney_disease_stage_3}_1825d`,
    `ckd_stage_2_to_stage_3_1825d`, `ckd_stage_3_to_stage_4_1095d`, `atrial_fibrillation_to_ischemic_stroke_3y`,
    `paroxysmal_to_persistent_afib_1095d`, `stroke_mortality_1095d`, `all_leukemia_mortality_1095d` and
    `pancreatic_cancer_mortality_730d`;
- 5 ICU tasks: `mortality/fixed_horizon/{3d,7d,28d,90d,365d}_after_first_24h_of_icu`.

Fewer than 10 positives or negatives in a split, so no longer listed since December 2026: 17 other
`disease_progression` tasks and `mortality/fixed_horizon/{1d,2d}_after_first_24h_of_icu`. Their task files name
`EHRShot` in the comment "Unlisted". They can still be extracted.

EHRSHOT defines 15 tasks (Wornow et al., 2023). Their MEDS-DEV counterparts:

| EHRSHOT task                              | MEDS-DEV task                                                        | Extractable from this release          |
| ----------------------------------------- | -------------------------------------------------------------------- | -------------------------------------- |
| Long length of stay (`guo_los`)           | `length_of_stay/hospital/shorter_than_7d_after_24h` (inverted label) | no: needs discharges                   |
| 30-day readmission (`guo_readmission`)    | `readmission/hospital/30d`                                           | no: needs discharges                   |
| ICU transfer (`guo_icu`)                  | `icu_transfer/in_hospital/first_24h`                                 | no: needs discharges                   |
| Thrombocytopenia (`lab_thrombocytopenia`) | `abnormal_lab/cbc/thrombocytopenia/next_result_*`                    | yes                                    |
| Hyperkalemia (`lab_hyperkalemia`)         | `abnormal_lab/blood_chemistry/hyperkalemia/next_result_*`            | yes                                    |
| Hypoglycemia (`lab_hypoglycemia`)         | `abnormal_lab/blood_chemistry/hypoglycemia/next_result_*`            | yes                                    |
| Hyponatremia (`lab_hyponatremia`)         | `abnormal_lab/blood_chemistry/hyponatremia/next_result_*`            | yes                                    |
| Anemia (`lab_anemia`)                     | `abnormal_lab/cbc/anemia/next_result_*`                              | yes                                    |
| Hypertension (`new_hypertension`)         | `new_diagnosis/after_discharge/essential_hypertension_1y`            | no: needs discharges                   |
| Hyperlipidemia (`new_hyperlipidemia`)     | `new_diagnosis/after_discharge/hyperlipidemia_1y`                    | no: needs discharges                   |
| Pancreatic cancer (`new_pancan`)          | `new_diagnosis/after_discharge/pancreatic_cancer_1y`                 | no: needs discharges                   |
| Celiac disease (`new_celiac`)             | `new_diagnosis/after_discharge/celiac_disease_1y`                    | no: needs discharges                   |
| Lupus (`new_lupus`)                       | `new_diagnosis/after_discharge/systemic_lupus_erythematosus_1y`      | no: needs discharges                   |
| Acute MI (`new_acutemi`)                  | `new_diagnosis/after_discharge/acute_myocardial_infarction_1y`       | no: needs discharges                   |
| Chest X-ray findings (`chexpert`)         | none                                                                 | no: labels come from radiology reports |

- **Lab tasks.** EHRSHOT's four classes (normal, mild, moderate, severe) become three binary tasks per lab
    (`next_result_mild_or_worse`, `next_result_moderate_or_worse`, `next_result_severe`). Extracted from this release with
    the predicates here, they reproduce every original EHRSHOT label time and label for thrombocytopenia and
    hyponatremia; for the other three labs, ACES adds 0.1-1.3% of label times, the results without a unit that EHRSHOT
    skips (ACES predicates can't filter on units).
- **Discharge-based tasks.** EHRSHOT predicts at 23:59 on the day of admission or discharge; MEDS-DEV predicts 24 hours
    after admission, or at discharge. With visit ends taken from the EHRSHOT OMOP release, these tasks reproduce about 95%
    of EHRSHOT's admissions and discharges, with the same label for over 99% of them. EHRSHOT only counts `Visit/IP` as
    an admission; the `hospital_admission` predicate here also includes `Visit/ERIP`.
- **Diagnoses.** As in EHRSHOT, each diagnosis predicate is a root SNOMED concept and its descendants.
- **CheXpert.** The labels are 14 findings that the CheXpert labeler extracted from radiology reports, which are not in
    this release; they can't be expressed with ACES predicates.

## MEDS-transformation

EHRSHOT is available in three formats: Original (compatible with benchmark repository), MEDS (Medical Event Data Standard), and OMOP (full OMOP table dumps). The MEDS version contains the same exact data as the Original dataset but in MEDS-compatible format.[1]

### Which version `predicates.yaml` targets

The predicates target the **official MEDS release** (`EHRSHOT => MEDS ETL` 1.0, MEDS 0.3.3), with codes such as
`LOINC/2951-2`, `Visit/IP`, and `CARE_SITE/<id>`. They do not match a MEDS dataset converted from the OMOP
download with MEDS-Extract, which writes codes as `LOINC//2951-2` and conditions/visits with `//start` and
`//end` suffixes.

Notable properties of the official MEDS release:

- **No discharge events.** Visits are recorded only at their start (`Visit/IP`, `Visit/ER`, `Visit/ERIP`, ...),
    so `hospital_discharge` and `icu_discharge` are deliberately left undefined.
- **Most `Visit/IP` events are not hospital stays.** About three quarters of them are same-day inpatient appointments
    (imaging, anesthesia) that EHRSHOT does not count as admissions. Only the visit end tells them apart, so
    `hospital_admission` over-counts admissions in this release.
- **ICU stays can't be verified.** ICU care sites use the release's own care-site IDs, which differ from the
    OMOP `care_site` IDs, so the `icu_admission` IDs can't be checked against care-site names.
- **Birth and death** are `SNOMED/3950001` and `Condition Type/OMOP4822053` rather than `MEDS_BIRTH` and
    `MEDS_DEATH`; `predicates.yaml` overrides the tasks' `birth` and `death` predicates accordingly.
- **WBC:** `LOINC/6690-2` holds erythrocyte-scale values (MIL/uL); white-cell counts are under `LOINC/20584-9`.
- **Bicarbonate** uses total CO2 (`LOINC/2028-9`) and `LOINC/1959-6`; `LOINC/2021-4` is venous pCO2.

EHRSHOT's OMOP release, converted with OMOP_MEDS, is the separate dataset [`EHRShot-OMOP`](../EHRShot-OMOP/README.md),
with its own predicates. It has visit-end events, `MEDS_DEATH` and ICU stays from `visit_detail`, but its inpatient
visits include same-day appointments, so its discharge-based tasks are definable but not yet listed.

## Sources

1. [EHRSHOT Official Website](https://ehrshot.stanford.edu)
2. [EHRSHOT Research Paper](https://arxiv.org/html/2307.02028v3)
3. [GitHub Repository](https://github.com/som-shahlab/ehrshot-benchmark)
4. [Redivis Dataset Portal](https://redivis.com/datasets/53gc-8rhx41kgt)
5. [Stanford AIMI Shared Datasets](https://stanfordaimi.azurewebsites.net/datasets/54c5d2a1-ef39-489e-b5f8-8f9e27e9750b)
6. [EHRSHOT License Agreement](https://shahlab.stanford.edu/doku.php?id=ehrshot_license)

## Disclaimer

Please refer to the data owners and the most up-to-date information when using this dataset in your research. The EHRSHOT dataset has not been reviewed or approved by the Food and Drug Administration and is for non-clinical, research and education use only.[3]

[1](https://github.com/som-shahlab/ehrshot-benchmark)
[2](https://openreview.net/forum?id=CsXC6IcdwI)
[3](https://shahlab.stanford.edu/doku.php?id=ehrshot_license)
[4](https://redivis.com/datasets/6m7p-7yhq70029)
[5](https://redivis.com/datasets/53gc-8rhx41kgt)
[6](https://arxiv.org/html/2307.02028v3)
[7](https://proceedings.neurips.cc/paper_files/paper/2023/file/d42db1f74df54cb992b3956eb7f15a6f-Supplemental-Datasets_and_Benchmarks.pdf)
[8](https://stanfordaimi.azurewebsites.net/datasets/54c5d2a1-ef39-489e-b5f8-8f9e27e9750b)
[9](https://redivis.com/ShahLab/datasets)
[10](https://ehrshot.stanford.edu)
[11](https://shahlab.stanford.edu/doku.php?id=ehrshot)
[12](https://www.gosfield.com/images/PDF/Shay.JMPM.Your_EHR_License_Agmt.July-Aug_2014.pdf)
[13](https://neurips.cc/virtual/2023/poster/73656)
