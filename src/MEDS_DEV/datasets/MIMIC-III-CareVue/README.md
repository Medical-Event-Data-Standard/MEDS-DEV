# MIMIC-III CareVue subset

## Description

The MIMIC-III Clinical Database CareVue subset v1.4 is MIMIC-III v1.4 restricted to patients whose ICU
stays were charted in Philips CareVue (admissions 2001–2008) and who have no hospitalization in MIMIC-IV
v2.0 (6,636 subjects were removed).[1][2] It holds 23,692 subjects, 26,836 hospital admissions and 28,391
ICU stays, with ICD-9 diagnoses and procedures only.

Full MIMIC-III repeats MIMIC-IV's 2008–2012 admissions under different identifiers and date shifts, which
cannot be linked or removed, so it is not offered here. The CareVue subset has **no overlap with MIMIC-IV**,
which makes it safe as an out-of-time and charting-system shift test set for models trained on MIMIC-IV.
Where the two datasets record the same thing (hospital lab item ids, admissions, ICU stays, deaths), the
codes are spelled as in the MIMIC-IV entry; CareVue chart item ids (below 220000) differ from MIMIC-IV's
MetaVision ones.

Keep in mind when comparing results:

- **Mortality-biased.** The removed subjects are those who came back to the hospital during MIMIC-IV's
    period, that is, survivors. Death rates are therefore higher than in MIMIC-III as a whole.
- **Neonates.** About a third of the subjects (7,870) are neonates (8,100 NICU stays). Task cohorts are not
    restricted by age.
- **CareVue only, ICD-9 only.** There are no MetaVision tables and no ICD-10 codes.
- **Ages over 89** are shifted by MIMIC-III to about 300 years (820 subjects); the date of birth is kept as
    recorded.
- Lab results are timed at specimen collection (MIMIC-III has no result time), and prescriptions at day
    resolution.

## Access Requirements

Taken from [PhysioNet](https://physionet.org/content/mimic3-carevue/1.4/):

- **Access Policy**: Credentialed access
- **License (for files)**: PhysioNet Credentialed Health Data License Version 1.5.0
- **Data Use Agreement**: PhysioNet Credentialed Health Data Use Agreement Version 1.5.0
- **Required training**: CITI Data or Specimens Only Research

The ETL downloads the source files from PhysioNet. Set `DATASET_DOWNLOAD_USERNAME` and
`DATASET_DOWNLOAD_PASSWORD` to the credentials of an account with access before running it.

## Supported Tasks

A task is listed when every split of its cohort on the full CareVue build has at least 10 positive and 10
negative labels (cohorts extracted with ACES 0.8.2). That holds for these 88 tasks:

- `tasks/abnormal_lab/blood_chemistry/elevated_creatinine/first_24h.yaml`
- `tasks/abnormal_lab/blood_chemistry/elevated_creatinine/until_discharge_after_24h.yaml`
- `tasks/abnormal_lab/blood_chemistry/hyperkalemia/next_result_mild_or_worse.yaml`
- `tasks/abnormal_lab/blood_chemistry/hyperkalemia/next_result_moderate_or_worse.yaml`
- `tasks/abnormal_lab/blood_chemistry/hyperkalemia/next_result_severe.yaml`
- `tasks/abnormal_lab/blood_chemistry/hypoglycemia/next_result_mild_or_worse.yaml`
- `tasks/abnormal_lab/blood_chemistry/hypoglycemia/next_result_moderate_or_worse.yaml`
- `tasks/abnormal_lab/blood_chemistry/hypoglycemia/next_result_severe.yaml`
- `tasks/abnormal_lab/blood_chemistry/hyponatremia/first_24h.yaml`
- `tasks/abnormal_lab/blood_chemistry/hyponatremia/next_result_mild_or_worse.yaml`
- `tasks/abnormal_lab/blood_chemistry/hyponatremia/next_result_moderate_or_worse.yaml`
- `tasks/abnormal_lab/blood_chemistry/hyponatremia/next_result_severe.yaml`
- `tasks/abnormal_lab/blood_chemistry/hyponatremia/until_discharge_after_24h.yaml`
- `tasks/abnormal_lab/blood_chemistry/metabolic_acidosis/first_24h.yaml`
- `tasks/abnormal_lab/cbc/anemia/first_24h.yaml`
- `tasks/abnormal_lab/cbc/anemia/next_result_mild_or_worse.yaml`
- `tasks/abnormal_lab/cbc/anemia/next_result_moderate_or_worse.yaml`
- `tasks/abnormal_lab/cbc/anemia/next_result_severe.yaml`
- `tasks/abnormal_lab/cbc/anemia/until_discharge_after_24h.yaml`
- `tasks/abnormal_lab/cbc/leukocytosis/first_24h.yaml`
- `tasks/abnormal_lab/cbc/leukocytosis/until_discharge_after_24h.yaml`
- `tasks/abnormal_lab/cbc/thrombocytopenia/first_24h.yaml`
- `tasks/abnormal_lab/cbc/thrombocytopenia/next_result_mild_or_worse.yaml`
- `tasks/abnormal_lab/cbc/thrombocytopenia/next_result_moderate_or_worse.yaml`
- `tasks/abnormal_lab/cbc/thrombocytopenia/next_result_severe.yaml`
- `tasks/abnormal_lab/cbc/thrombocytopenia/until_discharge_after_24h.yaml`
- `tasks/abnormal_lab/vital/hypotension/first_24h.yaml`
- `tasks/disease_progression/heart_failure_mortality_1095d.yaml`
- `tasks/disease_progression/heart_failure_to_acute_kidney_failure_1y.yaml`
- `tasks/disease_progression/hypertension_to_heart_failure_1825d.yaml`
- `tasks/disease_progression/stroke_mortality_1095d.yaml`
- `tasks/icu_transfer/in_hospital/first_24h.yaml`
- `tasks/icu_transfer/next_24h/first_24h.yaml`
- `tasks/length_of_stay/hospital/discharge_within_7d_after_48h.yaml`
- `tasks/length_of_stay/hospital/shorter_than_48h_after_24h.yaml`
- `tasks/length_of_stay/hospital/shorter_than_7d_after_24h.yaml`
- `tasks/length_of_stay/icu/discharge_in_2h_to_24h_hourly.yaml`
- `tasks/length_of_stay/icu/shorter_than_3d_after_24h.yaml`
- `tasks/mortality/decompensation/icu_hourly_24h.yaml`
- `tasks/mortality/fixed_horizon/1d_after_first_24h_of_icu.yaml`
- `tasks/mortality/fixed_horizon/28d_after_first_24h_of_icu.yaml`
- `tasks/mortality/fixed_horizon/2d_after_first_24h_of_icu.yaml`
- `tasks/mortality/fixed_horizon/365d_after_first_24h_of_icu.yaml`
- `tasks/mortality/fixed_horizon/3d_after_first_24h_of_icu.yaml`
- `tasks/mortality/fixed_horizon/7d_after_first_24h_of_icu.yaml`
- `tasks/mortality/fixed_horizon/90d_after_first_24h_of_icu.yaml`
- `tasks/mortality/in_hospital/first_12h_of_icu.yaml`
- `tasks/mortality/in_hospital/first_24h.yaml`
- `tasks/mortality/in_hospital/first_24h_of_icu.yaml`
- `tasks/mortality/in_hospital/first_48h.yaml`
- `tasks/mortality/in_hospital/first_48h_of_icu.yaml`
- `tasks/mortality/in_hospital/first_72h_of_icu.yaml`
- `tasks/mortality/in_icu/first_24h.yaml`
- `tasks/mortality/in_icu/first_24h_gap_2h.yaml`
- `tasks/mortality/in_icu/first_24h_gap_4h.yaml`
- `tasks/mortality/in_icu/first_24h_gap_6h.yaml`
- `tasks/mortality/in_icu/first_24h_gap_8h.yaml`
- `tasks/mortality/next_24h/first_24h.yaml`
- `tasks/mortality/post_discharge/32d.yaml`
- `tasks/new_diagnosis/after_admission/pulmonary_embolism_90d.yaml`
- `tasks/new_diagnosis/after_discharge/acute_myocardial_infarction_1y.yaml`
- `tasks/new_diagnosis/after_discharge/essential_hypertension_1y.yaml`
- `tasks/new_diagnosis/after_discharge/hyperlipidemia_1y.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/acute_myocardial_infarction_365d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/all_cause_mortality_365d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/atrial_fibrillation_1825d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/chronic_ischemic_heart_disease_1825d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/chronic_kidney_disease_1095d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/chronic_obstructive_pulmonary_disease_1825d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/dyslipidemia_1095d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/heart_failure_1095d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/hypertension_1095d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/hypothyroidism_1095d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/peripheral_artery_disease_1825d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/pneumonia_365d.yaml`
- `tasks/new_diagnosis/after_discharge_30d_blackout/type_2_diabetes_1095d.yaml`
- `tasks/new_diagnosis/sliding_monthly/end_stage_renal_disease.yaml`
- `tasks/phenotyping/hospital_stay/heart_failure.yaml`
- `tasks/phenotyping/hospital_stay/septicemia.yaml`
- `tasks/phenotyping/icu_stay/acute_kidney_failure.yaml`
- `tasks/readmission/hospital/30d.yaml`
- `tasks/readmission/hospital/30d_after_chronic_kidney_disease_stay.yaml`
- `tasks/readmission/hospital/30d_after_chronic_obstructive_pulmonary_disease_stay.yaml`
- `tasks/readmission/hospital/30d_after_coronary_artery_disease_stay.yaml`
- `tasks/readmission/hospital/30d_after_heart_failure_stay.yaml`
- `tasks/readmission/hospital_or_death/30d.yaml`
- `tasks/readmission/icu/30d.yaml`
- `tasks/readmission/icu/same_hospital_stay.yaml`

Notes on the predicates (`predicates.yaml`):

- **Labs** come from LABEVENTS, MIMIC-III's hospital laboratory (ICU included), with the MIMIC-IV entry's
    thresholds (`abnormally_*`) and the EHRShot entry's (`lab_*`). Chemistry and blood-gas items are
    combined, as are MIMIC-III's two hemoglobin (51222, 50811) and two WBC (51301, 51300) items. A
    measurement needs a numeric value. CareVue has no charted copies of these labs, unlike MetaVision.
- **Mean arterial pressure** is charted in CareVue (items 52, 456, 6702 and 443).
- **Diagnoses** are the ICD-9-CM parts of the MIMIC-IV entry's groups that a supported task uses, plus
    `hyperlipidemia` (ICD-9-CM 272.0–272.4). MIMIC-III records diagnoses per admission without times, and
    MIMIC-III-MEDS times them at discharge, as MIMIC-IV-MEDS does.
- Most `new_diagnosis` and `disease_progression` tasks have too few cases: the subset spans 2001–2008, and
    subjects who came back during MIMIC-IV's period were removed, so few subjects have long follow-up.

## MEDS Transformation

[`MIMIC-III-MEDS`](https://github.com/rvandewater/MIMIC_III_MEDS) 0.0.1, pinned in `requirements.txt`,
registers the `MIMIC-III` spec for MEDS-Extract's `meds-extract-run`. One spec builds full MIMIC-III, the
CareVue subset and the open demo; the recipes select the CareVue subset with `dataset_key=carevue` (the demo
recipe uses the 100-patient MIMIC-III demo, which also has MetaVision stays) and name the output
`MIMIC-III-CareVue`. The run downloads the release into `raw_input_dir`, builds the MEDS dataset and
enriches `metadata/codes.parquet` with suMEDS. The package requires Python `>=3.11.4,<3.14`. Every code a
supported task uses has events in a full 0.0.1 build. The ETL repository commits
[meds_summary_stats](https://github.com/Medical-Event-Data-Standard/meds_summary_stats) fingerprints
of this build and of the demo
([`tests/regression/`](https://github.com/rvandewater/MIMIC_III_MEDS/tree/main/tests/regression)),
which the [Datasets page](https://medical-event-data-standard.github.io/datasets) of the MEDS website
charts.

## Sources

1. [MIMIC-III CareVue subset on PhysioNet](https://physionet.org/content/mimic3-carevue/1.4/)
2. [MIMIC-III research paper](https://doi.org/10.1038/sdata.2016.35)
3. [MIMIC-III-MEDS ETL](https://github.com/rvandewater/MIMIC_III_MEDS)

## Disclaimer

Please refer to the data owners and the most up-to-date information when using this dataset in your research.
