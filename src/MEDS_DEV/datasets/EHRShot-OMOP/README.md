# EHRSHOT (OMOP release, converted with OMOP_MEDS)

## Description

[EHRSHOT](https://som-shahlab.github.io/ehrshot-website/docs/) is a benchmark dataset of de-identified, longitudinal
structured EHR data of 6,739 patients from Stanford Medicine (Wornow et al., 2023).[1][2] Besides its MEDS release,
which MEDS-DEV supports as [`EHRShot`](../EHRShot/README.md), EHRSHOT is distributed as OMOP CDM 5.3 tables of the
same patients. (Its `cdm_source` table says `v5.3.1`, and `visit_occurrence` and `visit_detail` use the 5.3 column
names, so convert it as 5.3.)

`EHRShot-OMOP` is that OMOP release (Redivis dataset `53gc-8rhx41kgt`, version v3.2) converted to MEDS with
[OMOP_MEDS](https://github.com/rvandewater/OMOP_MEDS) 0.8.0, with standard OMOP concepts (the default) and
`midnight_is_unknown_time=auto`. Its subjects are the OMOP `person` table, more than 99.8% of EHRSHOT's patients.

## Access Requirements

The same as for [`EHRShot`](../EHRShot/README.md#access-requirements): sign the EHRSHOT Credentialed Health Data
License and Data Use Agreement, with a verified institutional affiliation and valid CITI training in human research
subject protection and HIPAA.[3] The tables are distributed through [Redivis](https://redivis.com/datasets/53gc-8rhx41kgt).

## Building the dataset

The build is pinned to **OMOP_MEDS 0.8.0** (`requirements.txt`; MEDS-Extract 0.9, MEDS 0.4.1), **OMOP CDM 5.3**,
**EHRSHOT v3.2** and **`midnight_is_unknown_time=auto`**, with OMOP_MEDS' other defaults (`billing_leak_guard` on).
The predicates need it: OMOP_MEDS 0.6.0 emits no ICU (`visit_detail`) events, and its codes and times differ (see
[Changes from OMOP_MEDS 0.6.0](#changes-from-omop_meds-060)).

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
    pip install 'OMOP_MEDS[redivis]==0.8.0'
    read -rs REDIVIS_API_TOKEN && export REDIVIS_API_TOKEN # paste the token; kept out of the shell history
    meds-extract-download spec=./ehrshot_download.yaml output_dir=$OMOP_DIR
    ```

    `spec=` takes a registered pipeline name, so a spec file needs an explicit path (`./ehrshot_download.yaml` or an absolute
    one).

    Or let step 2 download them: when `raw_input_dir` holds no `person` table and `REDIVIS_API_TOKEN` is set,
    `meds-dev-dataset` writes this spec to its build directory and runs `meds-extract-download` into
    `raw_input_dir` before converting. The token is read from the environment only.

2. Convert the tables. `meds-dev-dataset` installs the pinned OMOP_MEDS (`requirements.txt`) and runs the
    conversion:

    ```bash
    meds-dev-dataset dataset=EHRShot-OMOP output_dir=$MEDS_DIR raw_input_dir=$OMOP_DIR
    ```

    With `REDIVIS_API_TOKEN` exported and an empty (or new) `$OMOP_DIR`, the same command downloads the tables
    first.

    This is the same as running, with OMOP_MEDS 0.8.0 installed:

    ```bash
    OMOP_VERSION=5.3 meds-extract-run spec=OMOP input_dir=$OMOP_DIR output_dir=$MEDS_DIR do_download=false \
    	dataset_version=v3.2 "overrides=['etl_metadata.dataset_name=EHRSHOT','++stage_cfg.midnight_is_unknown_time=auto']"
    ```

### Midnight times: `midnight_is_unknown_time=auto`

STARR-OMOP stores an unknown time of day as 00:00:00. With `auto`, OMOP_MEDS decides per datetime column and type
concept whether its midnights are unknown times: they are when 00:00:00 is at least 5 times as common as the other
whole hours. It then times those events at 23:59:59 of their day, so a date-only diagnosis, billing code or order no
longer sorts before the timed events of its day. Visit, `visit_detail` and observation-period starts with an unknown
time stay at 00:00. OMOP_MEDS' pre-check (`omop-meds-precheck`) recommends `auto` for this export: encounter,
billing and problem-list diagnoses, billing procedures, medication orders, patient-reported observations and visit
times are date-only, while lab results, medication administrations and `visit_detail` segments are timed. The
decisions are recorded in `metadata/dataset.json` (`omop_meds.midnight_decisions`).

- Events at 00:00:00 drop from 16.1% (OMOP_MEDS 0.6.0) to 1.5%; 15.6% of the events are now at 23:59:59.
- `false`, the OMOP_MEDS default, reproduces 0.6.0's times (and `meds_etl`'s), but leaks a date-only event into
    predictions made earlier the same day. EHRSHOT's own MEDS release moves these times to 23:59 as well.

The conversion splits subjects at random 80/10/10 into `train`, `tuning` and `held_out`. These are **not** EHRSHOT's
official splits; to use those, replace `metadata/subject_splits.parquet` with the splits of the EHRSHOT release.

## Supported Tasks

`EHRShot-OMOP` supports 24 tasks. A task lists this dataset when every split (`train`, `tuning`, `held_out`) of its
ACES 0.8.2 cohort has at least 10 positive and 10 negative labels (the rule of #419):

- the 15 EHRSHOT lab tasks, `abnormal_lab/{cbc,blood_chemistry}/<lab>/next_result_*` (thrombocytopenia,
    hyperkalemia, hypoglycemia, hyponatremia, anemia);
- 2 `disease_progression` tasks:
    `disease_progression/hypertension_to_{atrial_fibrillation,chronic_kidney_disease_stage_3}_1825d`;
- 7 ICU tasks that use only ICU stays, not hospital stays:
    `mortality/fixed_horizon/{28d,90d,365d}_after_first_24h_of_icu` (which `EHRShot` also supports),
    `length_of_stay/icu/{shorter_than_3d_after_24h,discharge_in_2h_to_24h_hourly}`,
    `mortality/decompensation/icu_hourly_24h` and `readmission/icu/30d`.

Fewer than 10 positives or negatives in a split, so not listed: the other 24 `disease_progression` tasks that
`EHRShot` supports, and `mortality/fixed_horizon/{1d,2d,3d,7d}_after_first_24h_of_icu`.

The diagnosis groups are those of `EHRShot`: every SNOMED concept that the ICD codes of the disease map to, as condition
onsets (`tests/ehrshot_snomed_groups.csv`). They were completed in December 2026. The tasks that read them were
extracted again and the listing stayed the same. Results of
`disease_progression/hypertension_to_atrial_fibrillation_1825d` from before are not comparable.

| ICU task (ACES 0.8.2)                                 | Positive rate |
| ----------------------------------------------------- | ------------: |
| `length_of_stay/icu/discharge_in_2h_to_24h_hourly`    |         28.8% |
| `length_of_stay/icu/shorter_than_3d_after_24h`        |         56.4% |
| `mortality/decompensation/icu_hourly_24h`             |          1.3% |
| `mortality/fixed_horizon/28d_after_first_24h_of_icu`  |         12.5% |
| `mortality/fixed_horizon/90d_after_first_24h_of_icu`  |         18.0% |
| `mortality/fixed_horizon/365d_after_first_24h_of_icu` |         24.3% |
| `readmission/icu/30d`                                 |         21.6% |

### ICU stays

ICU stays are the `visit_detail` segments with the Intensive Care visit concept (OMOP concept 32037),
`VISIT_DETAIL//Visit//OMOP4822460//start` and `//end`, for 9.5% of the subjects. Their times are real (none at
midnight), none ends before it starts, the median stay is 44 h, and 1.5% start within an hour after another ICU
segment of the same subject ended (unit transfers). Most other `visit_detail` segments are clinic and department
types (`NUCC`, `CMS Place of Service`) or have no concept.

The five `mortality/in_icu/*` tasks have fewer than 11 positive samples and are not listed: deaths have a date only,
are placed at 23:59:59, and so come after an ICU discharge on the same day.

### Definable but not supported: tasks that use hospital stays

The conversion has visit-end events, so the tasks that use `hospital_admission` or `hospital_discharge` (length of
stay, hospital readmission, in-hospital and post-discharge mortality, new diagnosis after discharge, in-stay lab
tasks, ICU transfer, in-hospital mortality after an ICU admission) are definable on it. None lists this dataset,
because the standard visit concept can't separate hospital stays from same-day inpatient appointments:

- About 80% of the `Visit//IP` visits (inpatient visit, OMOP concept 9201) start and end on the same day. They are
    inpatient-class appointments, such as imaging and anesthesia, not stays. Only the source visit values tell them
    apart, and the default conversion doesn't keep those.
- STARR records a date-only visit end as 00:00:00. With OMOP_MEDS 0.6.0, 53% of the `Visit//IP` visits therefore
    ended before their start, and 21% at it. With `midnight_is_unknown_time=auto` such an end is placed at 23:59:59, and
    OMOP_MEDS 0.7.0 corrects the remaining ends before their start: none ends before its start and 3.3% at it, but a
    same-day appointment now seems to last the whole day (median `Visit//IP` length 22 h).

On EHRSHOT's own cohorts, the discharge-triggered tasks worked well with OMOP_MEDS 0.6.0: they reproduced
95.6–99.7% of EHRSHOT's labels, and the new-diagnosis labels agreed with EHRSHOT's for 99.4–100% of them (see
below). But the extracted cohorts are 2.2 to 4.3 times larger than EHRSHOT's, and readmission has a prevalence of
56% (0.6.0: 66%; EHRSHOT: 13%). These tasks need visits that are hospital stays, such as a conversion that keeps the source
visit types (OMOP_MEDS' `prefer_source` option) or flags same-day inpatient visits.

The other undefined tasks need diagnosis groups that the `EHRShot` predicates don't define either.

### Validation against the original EHRSHOT labels

Labels were extracted with ACES 0.8.2, the version `meds-dev-task` uses, from the OMOP_MEDS 0.6.0 conversion and
compared with EHRSHOT's released labels. OMOP_MEDS 0.7.0 and 0.8.0 give the same lab-task sample and positive
counts (the billing guard moves no measurements); the other comparisons have not been redone on them. Labels
were compared lab tasks by subject and prediction minute, discharge tasks by subject and discharge date, admission tasks by
subject and admission date. "Reproduced" is the share of EHRSHOT's labels that ACES also extracts; "agreement" is the share of
those with the same label.

| EHRSHOT task                                                                                      | MEDS-DEV task                                                  | Reproduced   | Agreement   |
| ------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- | ------------ | ----------- |
| Thrombocytopenia                                                                                  | `abnormal_lab/cbc/thrombocytopenia/next_result_*`              | 99.6%        | 100.0%      |
| Hyperkalemia                                                                                      | `abnormal_lab/blood_chemistry/hyperkalemia/next_result_*`      | 99.3%        | 100.0%      |
| Hypoglycemia                                                                                      | `abnormal_lab/blood_chemistry/hypoglycemia/next_result_*`      | 95.6%        | 100.0%      |
| Hyponatremia                                                                                      | `abnormal_lab/blood_chemistry/hyponatremia/next_result_*`      | 91.0%        | 99.9–100.0% |
| Anemia                                                                                            | `abnormal_lab/cbc/anemia/next_result_*`                        | 99.5%        | 100.0%      |
| New hypertension, hyperlipidemia, pancreatic cancer, celiac disease, lupus, acute MI (not listed) | `new_diagnosis/after_discharge/*_1y`                           | 95.6–99.5%   | 99.4–100.0% |
| Long length of stay (not listed)                                                                  | `length_of_stay/hospital/shorter_than_7d_after_24h` (inverted) | 80.9%        | 92.9%       |
| 30-day readmission (not listed)                                                                   | `readmission/hospital/30d`                                     | 99.7%        | 85.7%       |
| ICU transfer (not listed)                                                                         | `icu_transfer/in_hospital/first_24h`                           | not compared | —           |

For the lab tasks, 96.5–99.2% of the extracted labels are EHRSHOT labels; the rest are results without a unit, which
EHRSHOT skips and ACES can't (as on `EHRShot`), and results that only one of the two releases has. Fewer hyponatremia
and hypoglycemia labels are reproduced because some of the codes in EHRSHOT's code sets (for example sodium
`LOINC/39791-9` and glucose in mmol/L, `LOINC/14749-6`) do not occur in this conversion.

## How it differs from `EHRShot`

|                     | `EHRShot` (EHRSHOT MEDS release)                  | `EHRShot-OMOP` (this dataset)                                                                  |
| ------------------- | ------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Source              | EHRSHOT's MEDS release (FEMR-derived, MEDS 0.3.3) | EHRSHOT's OMOP CDM 5.3 tables, v3.2, converted with OMOP_MEDS 0.8.0 (MEDS 0.4.1)               |
| Codes               | `LOINC/2951-2`, `SNOMED/59621000`, `Visit/IP`     | `LOINC//2951-2`, `SNOMED//59621000//start`, `Visit//IP//start`                                 |
| Visit ends          | none                                              | `Visit//<type>//end` for every visit                                                           |
| ICU                 | `CARE_SITE/<id>` events                           | `VISIT_DETAIL//Visit//OMOP4822460//start` and `//end`                                          |
| Birth and death     | `SNOMED/3950001`, `Condition Type/OMOP4822053`    | `MEDS_BIRTH`, `MEDS_DEATH`                                                                     |
| Unknown time of day | 23:59                                             | 23:59:59; 00:00 for visit, `visit_detail` and observation-period starts                        |
| Drug codes          | `RxNorm/<concept_code>`                           | `RxNorm//<concept_code>//start` and `//end`; drug eras `DRUG_ERA//RxNorm//<concept_code>//...` |
| Units               | strings                                           | strings (`unit` column)                                                                        |
| Provider specialty  | none                                              | `VISIT_SPECIALTY//<specialty>` at a visit's start                                              |
| Splits              | EHRSHOT's official splits                         | random 80/10/10                                                                                |
| `codes.parquet`     | descriptions, no parent codes                     | one row per code, with descriptions and parent codes                                           |

An event's OMOP table is the first part of its `source_block` (`<table>/<event>`, e.g.
`condition_occurrence/condition_occurrence`); OMOP_MEDS 0.8.0 writes no `table_name` column, and leaves out the
`record_type` and `provider_specialty` columns, which are off by default. No predicate here uses them.

## Changes in OMOP_MEDS 0.8.0

The build moved from OMOP_MEDS 0.7.0 to 0.8.0 (see
[Upgrading to 0.8.0](https://rvandewater.github.io/OMOP_MEDS/reference/upgrading/#upgrading-to-080)). The subjects,
the supported tasks, their positive rates and the visit and ICU figures above are the same (ACES 0.8.2, both builds):

- **Billing copies without a visit** are dropped when a billing row with a visit has the same person, time and code:
    3.7% fewer procedure and 0.6% fewer condition events. The diagnosis predicates lose 0.1–2.2% of their events and
    match the same subjects. The 24 listed tasks keep their sample and positive counts, but the 2 `disease_progression`
    tasks change 0.2% of their prediction times. 6 unlisted discharge-triggered tasks change by less than 0.4% of
    their positives.
- **Provider specialty**: a provider whose specialty concept is 0 no longer gets
    `VISIT_SPECIALTY//None//No matching concept`, so there are 12% fewer visit events, and the events at 00:00:00
    fall from 1.9% to 1.5%. No predicate uses them.
- **`codes.parquet`** lists each code's ancestors in `parent_codes`.

## Changes from OMOP_MEDS 0.6.0

This dataset was first built with OMOP_MEDS 0.6.0. OMOP_MEDS 0.7.0 changes the conversion as follows (see
[Upgrading to 0.7.0](https://rvandewater.github.io/OMOP_MEDS/reference/upgrading/)):

- **Codes** end in the `concept_code`, never the `concept_id`: drug exposures are now `RxNorm//<code>//start`. Era
    codes carry a prefix (`CONDITION_ERA//SNOMED//<code>//start`, `DRUG_ERA//...`), so diagnosis and drug predicates
    don't match era events. Notes are coded by note class.
- **ICU stays**: `visit_detail` segments become `VISIT_DETAIL//<vocabulary>//<code>//start` and `//end` events, which
    define `icu_admission` and `icu_discharge` here.
- **Midnights**: `midnight_is_unknown_time=auto` times date-only events at 23:59:59 (see above). In 0.6.0 they
    stayed at 00:00:00.
- **Billing and discharge times** (`billing_leak_guard`, on by default): billing records and discharge-type
    diagnoses of a visit are moved to the visit's end, `max(time, visit end)`. On STARR this moves about half of the
    diagnoses. A diagnosis billed for a stay is therefore known only at its discharge.
- **Visit and `visit_detail` ends before their start** are corrected.
- **Gender** comes from `gender_concept_id`: `GENDER//Female` and `GENDER//Male`.
- **Provider specialty events**, `VISIT_SPECIALTY//<specialty>`, at the start of a visit with a provider.
- **Categorical results** become `text_value`, **units** are strings, and `codes.parquet` has one row per code.
- **Leaner output**: no `table_name` column (see above), `record_type` and `provider_specialty` off by default, and
    era counts only on an era's `//end`. Identical events merge, so event counts drop slightly.

What this changes for the tasks (ACES 0.8.2, both conversions):

- The 15 lab tasks give the same sample and positive counts.
- The 26 `disease_progression` tasks keep their listing. Their prediction times move from 00:00 to 23:59:59 of the
    diagnosis day, or to the end of the visit a billing diagnosis belongs to. 12 of them change, each by fewer than 11
    samples (under 2% of the samples, at most 8% of the positives). The diagnosis predicates match the same subjects
    as with 0.6.0; their event counts change by −17% to +16%, as billing diagnoses move to their visit's end, where
    identical events merge.
- 24 ICU tasks become definable, and 11 of them are listed (see above).
- The tasks that use hospital stays change most, through the visit ends (see above), and stay unlisted. With the
    billing guard, the new-diagnosis-after-discharge tasks have 1.1 to 1.7 times as many positives as with 0.6.0
    (essential hypertension within a year 14.9% → 22.2%): a diagnosis billed for a stay now sits at the stay's end,
    likely after the discharges of the same-day inpatient appointments inside the stay. Readmission is 56% (0.6.0:
    66%).

## Caveats

- **Midnight times.** With `auto`, a date-only event is placed at 23:59:59, after every timed event of its day. A
    prediction made during the day no longer sees a diagnosis coded that day, but a prediction at 23:59:59 can sit
    next to events of the same second. Visit starts with an unknown time stay at 00:00.

- **Hospital stays.** `hospital_admission` and `hospital_discharge` include same-day inpatient appointments (see
    above).

- **Billing and discharge times.** With `billing_leak_guard` (on by default), a diagnosis billed for a visit
    counts from the visit's end. A disease-progression task triggered by such a diagnosis predicts at that end, not
    on the day the diagnosis was dated.

- **Records after death.** Almost every decedent has some record more than 30 days after `MEDS_DEATH`: 660 of 680
    (aggregates of the local OMOP_MEDS 0.8.0 build, counts below 10 withheld). Nearly all of these records are
    administrative, not care:

    - the observation period ends exactly 60 days after death for nearly every decedent. This is STARR's documented
        rule, to allow for events such as final notes;
    - drug exposure end dates (69% of these decedents);
    - administrative encounters that start after death (63%). These are coded `Medicare Specialty//A0` (mostly
        "History" and "Hx Scan" encounters) and `NUCC//251B00000X` (mostly "Orders Only", plus "Reconciled Outside
        Data"), not as `Visit//...`;
    - LOINC note-type codes and observations (50%).

    Clinical records after death are rare. A lab result after death occurs for 2.8% of decedents, and fewer than 10
    decedents have a clinical visit or an ICU stay starting after death. STARR takes deaths from Epic only; the Social
    Security death file is only in the identified dataset. It shifts all of a patient's dates, death included, by one
    random offset, so the shift does not move records past a death. Death dates are therefore as reliable as Epic's.
    The practical risk is different: a diagnosis recorded in an Orders Only encounter after death (10–13% of
    decedents in the two STARR datasets) can serve as a trigger or a label in diagnosis-based tasks.

- **Provider specialty** (`VISIT_SPECIALTY//...`) is the visit provider's specialty, written at the visit start.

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
