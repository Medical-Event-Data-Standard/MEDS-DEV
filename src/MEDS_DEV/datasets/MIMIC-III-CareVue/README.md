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

- `tasks/mortality/in_icu/first_24h.yaml`

## MEDS Transformation

[`MIMIC-III-MEDS`](https://github.com/rvandewater/MIMIC_III_CareVue_MEDS) 0.1.0, pinned in `requirements.txt`,
registers the `MIMIC-III` spec for MEDS-Extract's `meds-extract-run`. One spec builds full MIMIC-III, the
CareVue subset and the open demo; the recipes select the CareVue subset with `dataset_key=carevue` (the demo
recipe uses the 100-patient MIMIC-III demo, which also has MetaVision stays) and name the output
`MIMIC-III-CareVue`. The run downloads the release into `raw_input_dir`, builds the MEDS dataset and
enriches `metadata/codes.parquet` with suMEDS. The package requires Python `>=3.11.4,<3.14`. Every predicate
code has events in a full 0.1.0 build.

## Sources

1. [MIMIC-III CareVue subset on PhysioNet](https://physionet.org/content/mimic3-carevue/1.4/)
2. [MIMIC-III research paper](https://doi.org/10.1038/sdata.2016.35)
3. [MIMIC-III-MEDS ETL](https://github.com/rvandewater/MIMIC_III_CareVue_MEDS)

## Disclaimer

Please refer to the data owners and the most up-to-date information when using this dataset in your research.
