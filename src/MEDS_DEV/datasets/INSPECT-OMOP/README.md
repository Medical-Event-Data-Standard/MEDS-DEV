# INSPECT (OMOP tables, converted with OMOP_MEDS)

## Description

[INSPECT](https://som-shahlab.github.io/inspect-website/) is a multimodal dataset from Stanford Medicine of 19,402
patients with 23,248 CT pulmonary angiography (CTPA) studies performed to diagnose pulmonary embolism (Huang et al.,
2023).[1][2] Its structured EHR data is distributed as STARR-OMOP tables, which MEDS-DEV supports as
[`INSPECT`](../INSPECT/README.md) in a conversion made with `meds_etl`. The tables are OMOP CDM **5.3**: the
`cdm_source` table says `v5.3.1`.

`INSPECT-OMOP` is the same OMOP tables (Redivis `shahlab/inspect_ehr`, version v1.2) converted to MEDS with
[OMOP_MEDS](https://github.com/rvandewater/OMOP_MEDS) 0.7.0, with `prefer_source=true` and
`midnight_is_unknown_time=auto`. Its subjects are the OMOP `person` table, more than 99.9% of INSPECT's patients.
Unlike `INSPECT`, it has an end event for every visit and ICU stay, so the tasks that predict at or after a hospital or ICU discharge can be extracted.

## Access Requirements

The same as for [`INSPECT`](../INSPECT/README.md#access-requirements): the de-identified dataset is available for
non-commercial research use under the INSPECT data use agreement.[1][3] The EHR tables are distributed through
Stanford's Redivis platform.

## Building the dataset

The build is pinned to **OMOP_MEDS 0.7.0** (`requirements.txt`; MEDS-Extract 0.9, MEDS 0.4.1), **OMOP CDM 5.3**,
**INSPECT v1.2**, **`prefer_source=true`** and **`midnight_is_unknown_time=auto`**, with OMOP_MEDS' other defaults
(`billing_leak_guard` on). The predicates and the figures below match this build only:

- With the default `prefer_source=false`, events are coded with standard concepts, so the `STANFORD_VISIT`, `ICD10CM`
    and `ICD9CM` source codes that the predicates use don't occur, and the standard visit concepts can't separate
    hospital stays from same-day inpatient-class appointments.
- OMOP_MEDS 0.6.0 emits no ICU (`visit_detail`) events and keeps midnights (see
    [Changes from OMOP_MEDS 0.6.0](#changes-from-omop_meds-060)).

1. Download the OMOP tables of version v1.2 into a folder `$OMOP_DIR`. The tables include the OMOP vocabulary
    (`concept`, `concept_relationship`, ...), which the conversion needs. Either export them from Redivis, or use
    MEDS-Extract's `redivis` download source as described in the
    [OMOP_MEDS README](https://github.com/rvandewater/OMOP_MEDS#inspect-and-ehrshot-redivis), with a Redivis API token
    of an account with INSPECT access:

    ```yaml
    # inspect_download.yaml
    sources:
      dataset_version: v1.2
      dataset:
        - type: redivis
          organization: shahlab
          dataset: inspect_ehr:dzc6
          version: ${sources.dataset_version}
          api_token: ${oc.env:REDIVIS_API_TOKEN,null}
          tables: '*'
    ```

    ```bash
    pip install 'OMOP_MEDS[redivis]==0.7.0'
    export REDIVIS_API_TOKEN=...
    meds-extract-download spec=inspect_download.yaml output_dir=$OMOP_DIR
    ```

2. Convert the tables. `meds-dev-dataset` installs the pinned OMOP_MEDS (`requirements.txt`) and runs the
    conversion:

    ```bash
    meds-dev-dataset dataset=INSPECT-OMOP output_dir=$MEDS_DIR raw_input_dir=$OMOP_DIR
    ```

    This is the same as running, with OMOP_MEDS 0.7.0 installed:

    ```bash
    OMOP_VERSION=5.3 meds-extract-run spec=OMOP input_dir=$OMOP_DIR output_dir=$MEDS_DIR do_download=false \
    	dataset_version=v1.2 \
    	"overrides=['etl_metadata.dataset_name=INSPECT','++stage_cfg.prefer_source=true','++stage_cfg.midnight_is_unknown_time=auto']"
    ```

### Midnight times: `midnight_is_unknown_time=auto`

STARR-OMOP stores an unknown time of day as 00:00:00. With `auto`, OMOP_MEDS decides per datetime column and type
concept whether its midnights are unknown times: they are when 00:00:00 is at least 5 times as common as the other
whole hours. It then times those events at 23:59:59 of their day, so a date-only diagnosis, billing code or order no
longer sorts before the timed events of its day. Visit, `visit_detail` and observation-period starts with an unknown
time stay at 00:00. OMOP_MEDS' pre-check (`omop-meds-precheck`) recommends `auto` for these tables: encounter,
billing and problem-list diagnoses, billing procedures (including the CTPA code CPT 71275), medication orders and
visit times are date-only, while lab results, medication administrations and `visit_detail` segments are timed. The
decisions are recorded in `metadata/dataset.json` (`omop_meds.midnight_decisions`).

- Events at 00:00:00 drop from 17.6% to 1.9%; 18.0% of the events are now at 23:59:59.
- `false`, the OMOP_MEDS default, reproduces `meds_etl`'s times and so `INSPECT`'s task counts, but leaks a date-only
    event into predictions made earlier the same day.

The conversion splits subjects at random 80/10/10 into `train`, `tuning` and `held_out`. INSPECT's official splits
are defined per CTPA study in its cohort file, which is distributed with the images rather than with the EHR tables.
The numbers below come from a build with `++stage_cfg.n_subjects_per_shard=2000`, which changes the sharding and the
random split but not the events.

## Supported Tasks

`INSPECT-OMOP` supports 179 tasks. Of the 235 MEDS-DEV tasks, 196 are definable on it (69 on `INSPECT`). A task lists
this dataset when it is definable, its ACES 0.8.2 extraction has at least 11 positive and 11 negative samples, and its
label doesn't depend on ordering a date-only death against a hospital or ICU stay boundary on the same day (see
Caveats). The listed tasks are:

- the 7 INSPECT benchmark tasks predicted at a CTPA (`mortality/fixed_horizon/*_after_ctpa`,
    `readmission/after_ctpa/*`, `new_diagnosis/after_ctpa/pulmonary_hypertension_365d`). See
    [`INSPECT`](../INSPECT/README.md#supported-tasks) for how they map to the paper's tasks. Their prediction time is
    the end of the CTPA day here, and its start on `INSPECT` (see Caveats), so their counts differ slightly;
- 59 more tasks that `INSPECT` also supports: 51 `disease_progression` tasks,
    `new_diagnosis/after_admission/pulmonary_embolism_90d` and the 7 `mortality/fixed_horizon/*_after_first_24h_of_icu`
    tasks. 50 of them give the same counts on both conversions; the other 8 `disease_progression` tasks differ by one
    or two samples, and `pulmonary_embolism_90d` has 5% more positives, because date-only diagnoses of the admission
    day now come after the admission;
- 104 tasks that need `hospital_discharge`, which `INSPECT` can't define: 11 `abnormal_lab`, 3 hospital length of
    stay, 5 hospital readmission, 2 hospital-stay phenotyping, and 83 new-diagnosis-after-discharge tasks;
- 9 more ICU tasks, which need `icu_discharge` or `hospital_discharge`: 2 ICU length of stay, 2 ICU transfer, 2 ICU
    readmission, ICU decompensation, acute kidney failure in an ICU stay, and
    `abnormal_lab/blood_chemistry/metabolic_acidosis/first_24h`.

Definable but not listed:

- `disease_progression/{barrett_esophagus_to_esophageal_cancer_1825d,gestational_diabetes_to_type_2_diabetes_1825d,inflammatory_bowel_disease_to_colorectal_cancer_1825d}`
    have fewer than 11 positive samples.
- `mortality/in_hospital/{first_24h,first_48h}`, `mortality/next_24h/first_24h`, `mortality/post_discharge/32d`,
    `readmission/hospital_or_death/30d`, `mortality/in_hospital/first_{12h,24h,48h,72h}_of_icu` and the five
    `mortality/in_icu/*` tasks depend on whether a death comes before or after a discharge. INSPECT's deaths have a
    date only, and both conversions place them at 23:59:59, after a discharge on the same day. Of the deaths within
    32 days after a discharge, 67% are on the discharge date, so these are mostly in-hospital deaths. In-hospital
    mortality is therefore 0.1–0.3%, and post-discharge mortality counts in-hospital deaths.

Not definable: 39 tasks that need diagnosis groups that the predicates don't define, as for `INSPECT`.

### ICU stays

ICU stays are the `visit_detail` segments with the Intensive Care visit concept (OMOP concept 32037,
`Visit/OMOP4822460`), the concept of `INSPECT`'s `icu_admission`: 5,265 segments of 2,954 subjects. Their times are
real (none at midnight), none ends before it starts, the median stay is 48 h, and 1.3% start within an hour after
another ICU segment of the same subject ended (unit transfers). The 7 ICU fixed-horizon mortality tasks give the same
counts as on `INSPECT`.

## How it differs from `INSPECT`

|                     | `INSPECT` (`meds_etl` conversion)                         | `INSPECT-OMOP` (this dataset)                                              |
| ------------------- | --------------------------------------------------------- | -------------------------------------------------------------------------- |
| Conversion          | `meds_etl.omop` 0.3.9.dev11, source concepts, MEDS 0.3.3  | OMOP_MEDS 0.7.0, `prefer_source=true`, MEDS 0.4.1                          |
| Codes               | `LOINC/2951-2`, `ICD10CM/I27.2`, `STANFORD_VISIT/<visit>` | `LOINC//2951-2`, `ICD10CM//I27.2//start`, `STANFORD_VISIT//<visit>//start` |
| Visit ends          | none (only an `end` column, which ACES can't use)         | `STANFORD_VISIT//<visit>//end` for every visit                             |
| ICU stays           | `visit_detail` starts, `Visit/OMOP4822460`                | `VISIT_DETAIL//Visit//OMOP4822460//start` and `//end`                      |
| Birth and death     | `MEDS_BIRTH`, `MEDS_DEATH`                                | the same                                                                   |
| Unknown time of day | 00:00:00                                                  | 23:59:59; 00:00 for visit, `visit_detail` and observation-period starts    |
| Units               | strings (`mg/dL`)                                         | strings                                                                    |
| Categorical results | `text_value`                                              | `text_value`                                                               |
| Provider specialty  | none                                                      | `VISIT_SPECIALTY//<specialty>` at a visit's start                          |
| Splits              | none                                                      | random 80/10/10                                                            |
| `codes.parquet`     | 386 codes described                                       | one row per code, nearly every code described, with parent codes           |

- **Predicates** are those of `INSPECT` with `V/c` written as `V//c`, plus `hospital_discharge` and `icu_discharge`
    from the end events of the same visits and ICU segments. `visit_ip_admission`, which the CTPA readmission tasks
    use, lists the same source visit codes as in `INSPECT`: the hospital encounters whose standard visit concept is
    Inpatient Visit (`Visit//IP` in `codes.parquet`). This build has no `Visit//IP` events of its own, since
    `prefer_source=true` codes visits with their source concept, so the predicate is the list of source codes that
    map to it.
- **Hospital stays** are the same 51,582 admissions in 13,591 subjects on both conversions. Every one has a
    discharge event, with the same length-of-stay distribution as the `end` column of the `INSPECT` conversion. No
    discharge comes before its admission, 0.7% are at the admission time, 8.5% of the stays last less than 24 hours,
    and the median stay lasts 4.1 days. Unlike in `EHRShot-OMOP`, same-day inpatient-class appointments are not
    counted as stays, because the source visit types tell them apart.
- **Event counts** are lower than in `INSPECT` for some codes, because MEDS-Extract drops exact duplicate events:
    by 0.1–0.5% for the lab predicates, and from 47,066 to 36,589 for CPT 71275, which is often billed twice for one
    study. The subjects and subject-days are the same (15,604 subjects, 23,639 subject-days for CPT 71275).

## Changes from OMOP_MEDS 0.6.0

This dataset was first built with OMOP_MEDS 0.6.0. OMOP_MEDS 0.7.0 changes the conversion as follows (see
[Upgrading to 0.7.0](https://rvandewater.github.io/OMOP_MEDS/reference/upgrading/)):

- **ICU stays**: `visit_detail` segments become `VISIT_DETAIL//<vocabulary>//<code>//start` and `//end` events, which
    define `icu_admission` and `icu_discharge` here. 25 ICU tasks become definable; 16 are listed.
- **Midnights**: `midnight_is_unknown_time=auto` times date-only events at 23:59:59 (see above). In 0.6.0 they
    stayed at 00:00:00.
- **Billing and discharge times** (`billing_leak_guard`, on by default): billing records and discharge-type
    diagnoses of a visit are moved to the visit's end, `max(time, visit end)`. A diagnosis or procedure billed for a
    stay is therefore known only at its discharge.
- **Visit and `visit_detail` ends before their start** are corrected.
- **Codes** end in the `concept_code`, never the `concept_id`: drug exposures are now `RxNorm//<code>//start`. Era
    codes carry a prefix (`CONDITION_ERA//SNOMED//<code>//start`, `DRUG_ERA//...`), which no predicate here uses.
    Notes are coded by note class.
- **Gender** comes from the source concept first with `prefer_source=true`, else `gender_concept_id`:
    `GENDER//Female` and `GENDER//Male` (and `GENDER//0` for fewer than 11 persons with neither).
- **Provider specialty events**, `VISIT_SPECIALTY//<specialty>`, at the start of a visit with a provider.
- **Categorical results** become `text_value`, **units** are strings, and `codes.parquet` has one row per code.
- **Leaner output**: no `table_name` column (an event's OMOP table is the first part of its `source_block`,
    `<table>/<event>`), `record_type` and `provider_specialty` off by default, and era counts only on an era's
    `//end`. Identical events merge, so event counts drop slightly. No predicate here uses these columns.

Every predicate except `icu_admission` and `icu_discharge` matches the same events as on 0.6.0 (platelets: one more
event). What this changes for the tasks (ACES 0.8.2, both conversions):

- **CTPA tasks.** CPT 71275 is date-only, so the trigger moves from 00:00 to 23:59:59 of the CTPA day, and with it
    every window by one day. 78 CTPA days whose patient died the next day now fall in the skipped first day and are
    no longer samples (23,598 → 23,520), and a death on day 30 now counts in 30-day mortality.
- **Diagnoses during a stay.** A date-only diagnosis on the admission day used to sort before the admission (00:00);
    it now comes after it (23:59:59). Hospital-stay phenotyping gains 13–17% positives (heart failure 13.0% → 14.7%,
    septicemia 8.5% → 10.0%), readmission after a heart-failure, kidney-disease, COPD or coronary-disease stay
    12–27% more samples, and pulmonary embolism after admission 5% more positives.
- **Diagnoses on the discharge day** now come after the discharge. The new-diagnosis-after-discharge tasks without
    a blackout gain positives: acute myocardial infarction and ischemic stroke with a 2-year history 6–7%, the
    others up to 1.6%. With the 30-day blackout, positives change by at most 3%.
- **Other listed tasks** change by less than 1% (lab tasks, length of stay, hospital readmission) or not at all (43
    of the 51 `disease_progression` tasks).
- No task loses its listing.

## Caveats

- **CTPA prediction times.** The CTPA tasks trigger on the billing code CPT 71275, which is recorded by date only.
    With `midnight_is_unknown_time=auto` it is placed at 23:59:59, so the prediction sees the whole CTPA day,
    including the scan's own results and diagnoses coded that day; on `INSPECT` (`meds_etl`, midnights kept) it is at
    00:00:00 and sees that day's date-only events but none of its timed ones. INSPECT itself predicts at the study
    time, from its cohort file, which is not part of the EHR release, so the trigger has not been matched against
    INSPECT's studies. The code is found in 15,604 of the 19,390 subjects (80%), on 23,639 subject-days (INSPECT has
    23,248 studies). The tasks skip the first day after the CTPA.
- **Date-only deaths.** INSPECT's deaths have dates but no times and are placed at 23:59:59, after any other event of
    that day (see above). Patients who die in hospital are therefore kept as samples of discharge-triggered tasks such
    as readmission, where they are negatives, and are counted as discharged in the length-of-stay tasks. About 1,400
    deaths (44%) fall on a discharge date. Short-horizon mortality labels (`1d_after_first_24h_of_icu`, ICU
    decompensation) are only as precise as a date.
- **Midnight times.** With `auto`, a date-only event is placed at 23:59:59, after every timed event of its day. A
    prediction made during the day no longer sees a diagnosis coded that day, but a prediction at 23:59:59 (the CTPA
    tasks) sees the whole day, and a diagnosis coded on a discharge day counts as made after the discharge. Visit
    starts with an unknown time stay at 00:00.
- **Provider specialty** (`VISIT_SPECIALTY//...`) is the visit provider's specialty, written at the visit start.

## Sources

1. [INSPECT website](https://som-shahlab.github.io/inspect-website/)
2. [INSPECT paper (arXiv:2311.10798)](https://arxiv.org/abs/2311.10798), NeurIPS 2023 Datasets and Benchmarks
    Track
3. [INSPECT on Stanford AIMI](https://aimi.stanford.edu/datasets/inspect-Multimodal-Dataset-for-Pulmonary-Embolism-Diagnosis-and-Prognosis)
4. [OMOP_MEDS](https://github.com/rvandewater/OMOP_MEDS)
