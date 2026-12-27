# COVID Data for Shared Learning (CDSL)

## Description

COVID Data for Shared Learning (CDSL) is a multimodal database of de-identified medical data from
4,479 patients hospitalized with confirmed or suspected COVID-19 in the Spanish HM Hospitales group
(2019-12-26 to 2021-02-13). It provides demographic, diagnostic, clinical and treatment tables, and
chest X-ray / CT images. MEDS-DEV uses the tabular data and the DICOM metadata, not the images.[1]

## Access Requirements

Taken from [PhysioNet](https://physionet.org/content/covid-data-shared-learning/1.0.0/):

- **Access Policy**: Contributor review
- **License (for files)**: PhysioNet Contributor Review Health Data License Version 1.5.0
- **Data Use Agreement**: PhysioNet Contributor Review Health Data Use Agreement Version 1.5.0
- **Required training**: CITI Data or Specimens Only Research

The ETL downloads the source files from PhysioNet. Set `DATASET_DOWNLOAD_USERNAME` and
`DATASET_DOWNLOAD_PASSWORD` to the credentials of an account with access before running it.

## Supported Tasks

21 tasks, each meeting MEDS-DEV's rule of at least 10 positive and 10 negative labels in every split
(`train`, `tuning`, `held_out`) on a full CDSL-MEDS 0.4.0 build of the 1.0.0 release, extracted with ACES 0.8.2:

- `abnormal_lab`: `cbc/anemia/first_24h`, and `until_discharge_after_24h` of elevated creatinine,
    hyponatremia, anemia, leukocytosis and thrombocytopenia;
- `icu_transfer`: `in_hospital/first_24h`;
- `length_of_stay`: `hospital/discharge_within_7d_after_48h`, `hospital/shorter_than_48h_after_24h`,
    `hospital/shorter_than_7d_after_24h`;
- `mortality`: `in_hospital/first_24h`, `in_hospital/first_48h`, `in_hospital/first_12h_of_icu`,
    `in_hospital/first_24h_of_icu`, `in_hospital/first_48h_of_icu`,
    `in_hospital/first_72h_of_icu`, `in_icu/first_24h` and its 2, 4, 6 and 8 h gap variants.

The two hourly ICU tasks (`mortality/decompensation/icu_hourly_24h`,
`length_of_stay/icu/discharge_in_2h_to_24h_hourly`) meet the count rule but are not supported: deaths, medications
and most lab results carry only their date (00:00), so an hourly prediction sees what was measured later that day.
The other tasks that name CDSL in an `# Unlisted` comment have fewer than 10 positives or 10 negatives in at least
one split. CDSL has one hospital stay per subject and no follow-up after the discharge, so it is not listed for
readmission, post-discharge mortality or new-diagnosis tasks.

Caveats:

- Hospital admission and discharge, and lab results after the admission date, carry only their date (00:00).
    "The first 24 hours" of a hospital-admission task is the admission date, and a result dated the next day
    sits exactly at hour 24, where ACES counts it as an input.
- Only deaths in hospital are recorded (see [Deaths](#deaths)). Mortality labels mean "died before the end of
    this stay".

`tasks/abnormal_lab/vital/hypotension/first_24h.yaml` is not supported: CDSL records systolic and diastolic
blood pressure but no mean arterial pressure. CDSL has no demo, so the integration tests do not exercise
these pairs.

## MEDS Transformation

[`CDSL-MEDS`](https://github.com/rvandewater/CDSL_MEDS) is a configuration-only
[MEDS-Extract](https://github.com/mmcdermott/MEDS_extract) pipeline, registered as `spec=CDSL` for
`meds-extract-run`, which downloads the release into `raw_input_dir`, builds the MEDS dataset and, as a last
step, enriches `metadata/codes.parquet` with suMEDS.[2] `requirements.txt` pins `CDSL-MEDS==0.4.0`. The
three Latin-1 encoded CDSL files are read with their encoding declared in the spec. The predicates use no code
the ETL renamed since 0.2.0, and every predicate code has events in a full 0.4.0 build. There is no public
demo, so only `build_full` is provided. Notable properties of the conversion:

- **One hospital stay per subject.** `HOSPITAL_ADMISSION` and `HOSPITAL_DISCHARGE//<destination>` are
    recorded to the day and placed at midnight, so "the first 24 hours" of the abnormal-lab tasks is the
    admission day. `ICU_ADMISSION` and `ICU_DISCHARGE` carry a time of day.
- **Diagnoses and stay summaries at discharge.** The coded diagnoses, procedures and neoplasms (since
    0.2.0) and the stay-level summaries `MECHANICAL_VENTILATION` and `INPATIENT_DIAGNOSIS//…` (since 0.3.0)
    have no time of their own and are placed at the hospital discharge, so a prediction made during the stay
    does not see them.
- **Age** is recorded in whole years at admission (`AGE_AT_ADMISSION`). The abnormal-lab tasks exclude
    children by requiring no `birth` in the 18 years before admission, so `predicates.yaml` defines `birth` as
    an age below 18 at that admission. This excludes exactly the subjects younger than 18. The `MEDS_BIRTH`
    event of 0.4.0 is a pseudo date (admission minus the age in years of 365.25 days) and is not used.
- **Labs** are `LAB//<item> -- <name>//<unit>` and are already in the tasks' units. Bicarbonate and total
    CO2 are reported only in blood-gas panels, so `bicarbonate` uses blood-gas HCO3.

### Deaths

CDSL records death only as the hospital discharge destination `Death`. Since CDSL-MEDS 0.3.0 such a discharge
keeps its `HOSPITAL_DISCHARGE//Death` event and also gets a `MEDS_DEATH` at the same (midnight) time: 550
events, one per subject. The tasks' own `death` predicate (`MEDS_DEATH`) therefore applies, and
`predicates.yaml` no longer overrides it. For most ICU deaths the midnight discharge falls before the ICU
discharge, so the in-ICU target window still sees it. Deaths after discharge are not recorded.

## Changes in CDSL-MEDS 0.3.0 and 0.4.0

Up to 0.2.0, the ETL placed `MECHANICAL_VENTILATION` ("ventilated at some point during the stay") and
`INPATIENT_DIAGNOSIS//…` (the COVID-related diagnosis of the stay) at the hospital admission, so every
prediction made during the stay saw how the stay went. Models trained on a 0.2.0 build had both in their
inputs from the admission on. The output changes since 0.2.0 are:

- 0.3.0: `MECHANICAL_VENTILATION` and `INPATIENT_DIAGNOSIS//…` move to the hospital discharge
    ([CDSL_MEDS#28](https://github.com/rvandewater/CDSL_MEDS/issues/28)); `MEDS_DEATH` is added at every
    discharge to `Death`.
- 0.4.0: `MEDS_BIRTH` is added at the admission minus the age. A subject's first event is now decades before
    the admission, so anything that took the first event as the start of the stay must use
    `HOSPITAL_ADMISSION`.

No other code, value or time changes. No predicate reads the moved codes, so the labels of every task
evaluated on CDSL (21 listed and 15 unlisted) are the same as on 0.2.0, split by split. The leak was in
the model inputs, not in the labels: results from 0.2.0 builds should be redone on 0.4.0.

## Sources

1. [CDSL v1.0.0 on PhysioNet](https://physionet.org/content/covid-data-shared-learning/1.0.0/)
    ([doi:10.13026/1176-6c44](https://doi.org/10.13026/1176-6c44))
2. [CDSL-MEDS ETL](https://github.com/rvandewater/CDSL_MEDS), release 0.4.0
    ([doi:10.5281/zenodo.24762820](https://doi.org/10.5281/zenodo.24762820))
