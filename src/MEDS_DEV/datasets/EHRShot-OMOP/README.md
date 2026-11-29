# EHRSHOT (OMOP release, converted with OMOP_MEDS)

## Description

[EHRSHOT](https://som-shahlab.github.io/ehrshot-website/docs/) is a benchmark dataset of de-identified, longitudinal
structured EHR data of 6,739 patients from Stanford Medicine (Wornow et al., 2023).[1][2] Besides its MEDS release,
which MEDS-DEV supports as [`EHRShot`](../EHRShot/README.md), EHRSHOT is distributed as OMOP CDM 5.3 tables of the
same patients. (Its `cdm_source` table says `v5.3.1`, and `visit_occurrence` and `visit_detail` use the 5.3 column
names, so convert it as 5.3.)

`EHRShot-OMOP` is that OMOP release (Redivis dataset `53gc-8rhx41kgt`, version v3.2) converted to MEDS with
[OMOP_MEDS](https://github.com/rvandewater/OMOP_MEDS) 0.6.0, with its default settings (standard OMOP concepts). The
conversion has 6,731 subjects (the OMOP `person` table) and about 59 M events.

## Access Requirements

The same as for [`EHRShot`](../EHRShot/README.md#access-requirements): sign the EHRSHOT Credentialed Health Data
License and Data Use Agreement, with a verified institutional affiliation and valid CITI training in human research
subject protection and HIPAA.[3] The tables are distributed through [Redivis](https://redivis.com/datasets/53gc-8rhx41kgt).

## Building the dataset

The build is pinned to **OMOP_MEDS 0.6.0** (MEDS-Extract 0.9, MEDS 0.4.1), **OMOP CDM 5.3**, and **EHRSHOT v3.2**.

1. Download the OMOP tables of version v3.2 (the "Tables" tab of the Redivis dataset) into a folder `$OMOP_DIR`. The
    tables include the OMOP vocabulary (`concept`, `concept_relationship`, ...), which the conversion needs. Either
    export them from the Redivis web page, or use MEDS-Extract's `redivis` download source as described in the
    [OMOP_MEDS README](https://github.com/rvandewater/OMOP_MEDS#inspect-and-ehrshot-redivis), with a Redivis API
    token of an account with EHRSHOT access:

    ```yaml
    # ehrshot_download.yaml
    sources:
      dataset_version: v3.2
      dataset:
        - type: redivis
          organization: shahlab
          dataset: ehrshot:53gc
          version: ${sources.dataset_version}
          api_token: ${oc.env:REDIVIS_API_TOKEN,null}
          tables: '*'
    ```

    ```bash
    pip install 'OMOP_MEDS[redivis]==0.6.0'
    export REDIVIS_API_TOKEN=...
    meds-extract-download spec=ehrshot_download.yaml output_dir=$OMOP_DIR
    ```

2. Convert the tables. `meds-dev-dataset` installs OMOP_MEDS 0.6.0 (`requirements.txt`) and runs the conversion:

    ```bash
    meds-dev-dataset dataset=EHRShot-OMOP output_dir=$MEDS_DIR raw_input_dir=$OMOP_DIR
    ```

    This is the same as running, with OMOP_MEDS 0.6.0 installed:

    ```bash
    OMOP_VERSION=5.3 meds-extract-run spec=OMOP input_dir=$OMOP_DIR output_dir=$MEDS_DIR do_download=false \
    	dataset_version=v3.2 "overrides=['etl_metadata.dataset_name=EHRSHOT']"
    ```

The conversion splits subjects at random 80/10/10 into `train`, `tuning` and `held_out`. These are **not** EHRSHOT's
official splits; to use those, replace `metadata/subject_splits.parquet` with the splits of the EHRSHOT release.

## Supported Tasks

`EHRShot-OMOP` supports 41 tasks:

- the 15 EHRSHOT lab tasks, `abnormal_lab/{cbc,blood_chemistry}/<lab>/next_result_*` (thrombocytopenia,
    hyperkalemia, hypoglycemia, hyponatremia, anemia);
- the 26 `disease_progression/*` tasks that `EHRShot` supports. All have both classes, though six have fewer than
    11 positive labels.

`disease_progression/barrett_esophagus_to_esophageal_cancer_1825d` has no positive label.

### Definable but not supported: tasks that use hospital stays

The conversion has visit-end events, so the 67 tasks that use `hospital_admission` or `hospital_discharge` (length of
stay, readmission, in-hospital and post-discharge mortality, new diagnosis after discharge, in-stay lab tasks) are
definable on it. None lists this dataset, because the standard visit concept can't separate hospital stays from
same-day inpatient appointments:

- About 80% of the `Visit//IP` visits (inpatient visit, OMOP concept 9201) start and end on the same day. They are
    inpatient-class appointments, such as imaging and anesthesia, not stays. Only the source visit values tell them
    apart, and the default conversion doesn't keep those.
- 88% of these same-day visits end at or before their start, at 00:00:00 of their day, because STARR records a
    date-only visit end as midnight. A readmission task triggered at such an end counts the visit's own start as the
    readmission.

On EHRSHOT's own cohorts, the discharge-triggered tasks work well: they reproduce 95.6–99.7% of EHRSHOT's labels,
and the new-diagnosis labels agree with EHRSHOT's for 99.4–100% of them (see below). But the extracted cohorts are
2.2 to 4.3 times larger than EHRSHOT's, only 23–37% of the extracted samples are EHRSHOT samples, and readmission
has a prevalence of 66% (EHRSHOT: 13%). These tasks need visits that are hospital stays, such as a conversion that keeps the
source visit types (OMOP_MEDS' `prefer_source` option) or flags same-day inpatient visits.

ICU tasks are not definable: OMOP_MEDS 0.6.0 emits no `visit_detail` events (OMOP_MEDS issue #47), and the
`CARE_SITE/<id>` codes of `EHRShot`'s `icu_admission` are not OMOP care-site IDs. The other undefined tasks need
diagnosis groups that the `EHRShot` predicates don't define either.

### Validation against the original EHRSHOT labels

Labels were extracted with ACES 0.8.2, the version `meds-dev-task` uses, and compared with EHRSHOT's released
labels: lab tasks by subject and prediction minute, discharge tasks by subject and discharge date, admission tasks by
subject and admission date. "Reproduced" is the share of EHRSHOT's labels that ACES also extracts; "agreement" is the share of
those with the same label.

| EHRSHOT task                                                                                      | MEDS-DEV task                                                  | Reproduced    | Agreement   |
| ------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- | ------------- | ----------- |
| Thrombocytopenia                                                                                  | `abnormal_lab/cbc/thrombocytopenia/next_result_*`              | 99.6%         | 100.0%      |
| Hyperkalemia                                                                                      | `abnormal_lab/blood_chemistry/hyperkalemia/next_result_*`      | 99.3%         | 100.0%      |
| Hypoglycemia                                                                                      | `abnormal_lab/blood_chemistry/hypoglycemia/next_result_*`      | 95.6%         | 100.0%      |
| Hyponatremia                                                                                      | `abnormal_lab/blood_chemistry/hyponatremia/next_result_*`      | 91.0%         | 99.9–100.0% |
| Anemia                                                                                            | `abnormal_lab/cbc/anemia/next_result_*`                        | 99.5%         | 100.0%      |
| New hypertension, hyperlipidemia, pancreatic cancer, celiac disease, lupus, acute MI (not listed) | `new_diagnosis/after_discharge/*_1y`                           | 95.6–99.5%    | 99.4–100.0% |
| Long length of stay (not listed)                                                                  | `length_of_stay/hospital/shorter_than_7d_after_24h` (inverted) | 80.9%         | 92.9%       |
| 30-day readmission (not listed)                                                                   | `readmission/hospital/30d`                                     | 99.7%         | 85.7%       |
| ICU transfer                                                                                      | `icu_transfer/in_hospital/first_24h`                           | not definable | —           |

For the lab tasks, 96.5–99.2% of the extracted labels are EHRSHOT labels; the rest are results without a unit, which
EHRSHOT skips and ACES can't (as on `EHRShot`), and results that only one of the two releases has. Fewer hyponatremia
and hypoglycemia labels are reproduced because some of the codes in EHRSHOT's code sets (for example sodium
`LOINC/39791-9` and glucose in mmol/L, `LOINC/14749-6`) do not occur in this conversion.

## How it differs from `EHRShot`

|                     | `EHRShot` (EHRSHOT MEDS release)                  | `EHRShot-OMOP` (this dataset)                                                    |
| ------------------- | ------------------------------------------------- | -------------------------------------------------------------------------------- |
| Source              | EHRSHOT's MEDS release (FEMR-derived, MEDS 0.3.3) | EHRSHOT's OMOP CDM 5.3 tables, v3.2, converted with OMOP_MEDS 0.6.0 (MEDS 0.4.1) |
| Codes               | `LOINC/2951-2`, `SNOMED/59621000`, `Visit/IP`     | `LOINC//2951-2`, `SNOMED//59621000//start`, `Visit//IP//start`                   |
| Visit ends          | none                                              | `Visit//<type>//end` for every visit                                             |
| ICU                 | `CARE_SITE/<id>` events                           | none                                                                             |
| Birth and death     | `SNOMED/3950001`, `Condition Type/OMOP4822053`    | `MEDS_BIRTH`, `MEDS_DEATH`                                                       |
| Unknown time of day | 23:59                                             | 00:00:00                                                                         |
| Drug codes          | `RxNorm/<concept_code>`                           | `<vocabulary>//<concept_id>//start` and `//end`                                  |
| Splits              | EHRSHOT's official splits                         | random 80/10/10                                                                  |
| `codes.parquet`     | descriptions, no parent codes                     | descriptions and parent codes                                                    |

## Caveats

- **Midnight times (temporal leakage).** STARR-OMOP fills an unknown time of day with 00:00:00, for example for 74%
    of the condition start times; OMOP_MEDS keeps them, so about 16% of the events are at midnight. EHRSHOT's MEDS
    release moves them to 23:59 instead. With a prediction time during the day, such as the lab tasks' (one minute
    before a result), a date-only event of the same day, such as a diagnosis coded that evening, is in the input.
- **Hospital stays.** `hospital_admission` and `hospital_discharge` include same-day inpatient appointments (see
    above).
- **No ICU stays**, as above.
- **Drug codes** end in the OMOP concept ID rather than the concept code (OMOP_MEDS issue #48), and drug and
    condition eras are extra events. No predicate here uses them, but models see them.
- **Categorical results** (`value_as_concept_id`) are not in the conversion (OMOP_MEDS issue #50).
- **Units** are OMOP unit concept IDs (integers) in the `unit` column.

## Sources

1. [EHRSHOT website](https://som-shahlab.github.io/ehrshot-website/docs/)
2. [EHRSHOT paper (arXiv:2307.02028)](https://arxiv.org/abs/2307.02028)
3. [EHRSHOT license agreement](https://shahlab.stanford.edu/doku.php?id=ehrshot_license)
4. [EHRSHOT on Redivis](https://redivis.com/datasets/53gc-8rhx41kgt)
5. [OMOP_MEDS](https://github.com/rvandewater/OMOP_MEDS)

## Disclaimer

Please refer to the data owners and the most up-to-date information when using this dataset in your research. The
EHRSHOT dataset has not been reviewed or approved by the Food and Drug Administration and is for non-clinical,
research and education use only.[3]
