# Northwestern ICU (NWICU) Database

## Description

The Northwestern ICU (NWICU) database is a de-identified critical-care database containing data from
more than 25,000 patients treated in the Northwestern Medicine health system from 2020 through 2022. It
retains the MIMIC-IV hospital and ICU module structure and includes demographics, admissions, laboratory
measurements, diagnoses, medication administration, ICU stays, charted observations, and procedures.[1]

## Access Requirements

Taken from [PhysioNet](https://physionet.org/content/nwicu-northwestern-icu/0.1.0/):

- **Access Policy**: Credentialed access
- **License (for files)**: PhysioNet Credentialed Health Data License Version 1.5.0
- **Data Use Agreement**: PhysioNet Credentialed Health Data Use Agreement Version 1.5.0
- **Required training**: CITI Data or Specimens Only Research

The ETL downloads the source files from PhysioNet. Set `DATASET_DOWNLOAD_USERNAME` and
`DATASET_DOWNLOAD_PASSWORD` to the credentials of an account with access before running it.[2]

## Supported Tasks

## MEDS Transformation

[`NWICU-MEDS`](https://github.com/rvandewater/NWICU_MEDS) 1.2.0, a
[MEDS-Extract](https://github.com/mmcdermott/MEDS_extract) pipeline registered as `spec=NWICU` for
`meds-extract-run`, transforms the credentialed PhysioNet release into MEDS. Since 1.0.0 the ETL renamed
diagnoses (`ICD//<edition>//<code>`) and prescription ends (`END` instead of `STOP`), as listed under
"Breaking changes" in its README; the predicates use neither, and every predicate code has events in a full
1.2.0 build. Lab results that are not a plain number (for example `<` or `>` a limit) carry the placeholder value
`9999999`, so a predicate for high lab values needs `value_max: 9999999` with `value_max_inclusive: False`
([NWICU_MEDS#25](https://github.com/rvandewater/NWICU_MEDS/issues/25)). The MEDS-DEV recipe intentionally exposes only the full-data pipeline because NWICU does not
provide a public demo dataset.[2]

## Sources

1. [NWICU on PhysioNet](https://physionet.org/content/nwicu-northwestern-icu/0.1.0/)
2. [NWICU-MEDS ETL](https://github.com/rvandewater/NWICU_MEDS)
