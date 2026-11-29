# INSPECT (OMOP tables, converted with OMOP_MEDS)

## Description

[INSPECT](https://som-shahlab.github.io/inspect-website/) is a multimodal dataset from Stanford Medicine of 19,402
patients with 23,248 CT pulmonary angiography (CTPA) studies performed to diagnose pulmonary embolism (Huang et al.,
2023).[1][2] Its structured EHR data is distributed as STARR-OMOP tables, which MEDS-DEV supports as
[`INSPECT`](../INSPECT/README.md) in a conversion made with `meds_etl`. The tables are OMOP CDM **5.3**: the
`cdm_source` table says `v5.3.1`.

`INSPECT-OMOP` is the same OMOP tables (Redivis `shahlab/inspect_ehr`, version v1.2) converted to MEDS with
[OMOP_MEDS](https://github.com/rvandewater/OMOP_MEDS) 0.6.0 and `prefer_source=true`. The conversion has 19,390
subjects (the OMOP `person` table) and about 245 M events. Unlike `INSPECT`, it has an end event for every visit, so
the tasks that predict at or after a hospital discharge can be extracted.

## Access Requirements

The same as for [`INSPECT`](../INSPECT/README.md#access-requirements): the de-identified dataset is available for
non-commercial research use under the INSPECT data use agreement.[1][3] The EHR tables are distributed through
Stanford's Redivis platform.

## Building the dataset

The build is pinned to **OMOP_MEDS 0.6.0** (MEDS-Extract 0.9, MEDS 0.4.1), **OMOP CDM 5.3**, **INSPECT v1.2**, and
**`prefer_source=true`**. The predicates match this build only:

- With the default `prefer_source=false`, events are coded with standard concepts, so the `STANFORD_VISIT`, `ICD10CM`
    and `ICD9CM` source codes that the predicates use don't occur, and the standard visit concepts can't separate
    hospital stays from same-day inpatient-class appointments.
- OMOP_MEDS 0.7 (not yet released) changes the conversion: drug and era codes are built from the concept code,
    notes are coded by note class, units become strings, categorical results become `text_value`, and
    `visit_detail` events are added. The predicates here may still match, but the events, and the task counts below,
    differ. Use 0.6.0 with these predicates.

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
    pip install 'OMOP_MEDS[redivis]==0.6.0'
    export REDIVIS_API_TOKEN=...
    meds-extract-download spec=inspect_download.yaml output_dir=$OMOP_DIR
    ```

2. Convert the tables. `meds-dev-dataset` installs OMOP_MEDS 0.6.0 (`requirements.txt`) and runs the conversion:

    ```bash
    meds-dev-dataset dataset=INSPECT-OMOP output_dir=$MEDS_DIR raw_input_dir=$OMOP_DIR
    ```

    This is the same as running, with OMOP_MEDS 0.6.0 installed:

    ```bash
    OMOP_VERSION=5.3 meds-extract-run spec=OMOP input_dir=$OMOP_DIR output_dir=$MEDS_DIR do_download=false \
    	dataset_version=v1.2 "overrides=['etl_metadata.dataset_name=INSPECT','++stage_cfg.prefer_source=true']"
    ```

The conversion splits subjects at random 80/10/10 into `train`, `tuning` and `held_out`. INSPECT's official splits
are defined per CTPA study in its cohort file, which is distributed with the images rather than with the EHR tables.
The numbers below come from a build with `++stage_cfg.n_subjects_per_shard=2000`, which changes the sharding and the
random split but not the events.

## Supported Tasks

`INSPECT-OMOP` supports 163 tasks. Of the 235 MEDS-DEV tasks, 171 are definable on it (69 on `INSPECT`). A task lists
this dataset when it is definable, its ACES 0.8.2 extraction has at least 11 positive and 11 negative samples, and its
label doesn't depend on ordering a death against a discharge on the same day (see Caveats). The listed tasks are:

- the 7 INSPECT benchmark tasks predicted at a CTPA (`mortality/fixed_horizon/*_after_ctpa`,
    `readmission/after_ctpa/*`, `new_diagnosis/after_ctpa/pulmonary_hypertension_365d`). See
    [`INSPECT`](../INSPECT/README.md#supported-tasks) for how they map to the paper's tasks. They give the same samples
    and labels on both conversions;
- 52 more tasks that `INSPECT` also supports: 51 `disease_progression` tasks and
    `new_diagnosis/after_admission/pulmonary_embolism_90d`. Their counts are identical on both conversions;
- 104 tasks that need `hospital_discharge`, which `INSPECT` can't define: 11 `abnormal_lab`, 3 hospital length of
    stay, 5 hospital readmission, 2 hospital-stay phenotyping, and 83 new-diagnosis-after-discharge tasks.

Definable but not listed:

- `disease_progression/{barrett_esophagus_to_esophageal_cancer_1825d,gestational_diabetes_to_type_2_diabetes_1825d,inflammatory_bowel_disease_to_colorectal_cancer_1825d}`
    have fewer than 11 positive samples.
- `mortality/in_hospital/{first_24h,first_48h}`, `mortality/next_24h/first_24h`, `mortality/post_discharge/32d` and
    `readmission/hospital_or_death/30d` depend on whether a death comes before or after a discharge. INSPECT's deaths
    have a date only, and both conversions place them at 23:59:59, after a discharge on the same day. Of the deaths within 32 days after a
    discharge, 67% are on the discharge date, so these are mostly in-hospital deaths. In-hospital mortality is
    therefore 0.1%, and post-discharge mortality counts in-hospital deaths.

Not definable: 25 tasks that need ICU stays (no ICU events, see below; one of them,
`abnormal_lab/blood_chemistry/metabolic_acidosis/first_24h`, uses `icu_discharge` as a window end), and 39 tasks that
need diagnosis groups that the predicates don't define, as for `INSPECT`.

## How it differs from `INSPECT`

|                     | `INSPECT` (`meds_etl` conversion)                         | `INSPECT-OMOP` (this dataset)                                              |
| ------------------- | --------------------------------------------------------- | -------------------------------------------------------------------------- |
| Conversion          | `meds_etl.omop` 0.3.9.dev11, source concepts, MEDS 0.3.3  | OMOP_MEDS 0.6.0, `prefer_source=true`, MEDS 0.4.1                          |
| Codes               | `LOINC/2951-2`, `ICD10CM/I27.2`, `STANFORD_VISIT/<visit>` | `LOINC//2951-2`, `ICD10CM//I27.2//start`, `STANFORD_VISIT//<visit>//start` |
| Visit ends          | none (only an `end` column, which ACES can't use)         | `STANFORD_VISIT//<visit>//end` for every visit                             |
| ICU stays           | `visit_detail` starts, `Visit/OMOP4822460`                | none: OMOP_MEDS 0.6.0 emits no `visit_detail` events                       |
| Birth and death     | `MEDS_BIRTH`, `MEDS_DEATH`                                | the same                                                                   |
| Units               | strings (`mg/dL`)                                         | OMOP unit concept IDs (integers)                                           |
| Categorical results | `text_value`                                              | not converted                                                              |
| Splits              | none                                                      | random 80/10/10                                                            |
| `codes.parquet`     | 386 codes described                                       | nearly every code described, with parent codes                             |

- **Predicates** are those of `INSPECT` with `V/c` written as `V//c`, plus `hospital_discharge` from the visit end
    events of the same visits. `icu_admission` and `icu_discharge` are left undefined. `visit_ip_admission`, which the
    CTPA readmission tasks use, lists the same source visit codes as in `INSPECT`: the hospital encounters whose
    standard visit concept is Inpatient Visit (`Visit//IP` in `codes.parquet`). This build has no `Visit//IP` events
    of its own, since `prefer_source=true` codes visits with their source concept, so the predicate is the list of
    source codes that map to it.
- **Hospital stays** are the same 51,582 admissions in 13,591 subjects on both conversions. Every one has a
    discharge event, with the same length-of-stay distribution as the `end` column of the `INSPECT` conversion. No
    discharge comes before its admission, 1.1% are at the
    admission time, 8.5% of the stays last less than 24 hours, and the median stay lasts 4.1 days. Unlike in
    `EHRShot-OMOP`, same-day inpatient-class appointments are not counted as stays, because the source visit types tell
    them apart.
- **Event counts** are lower than in `INSPECT` for some codes, because MEDS-Extract drops exact duplicate events:
    by 0.1–0.5% for the lab predicates, and from 47,066 to 36,589 for CPT 71275, which is often billed twice for one
    study. The subjects and subject-days are the same (15,604 subjects, 23,639 subject-days for CPT 71275).

## Caveats

- **CTPA prediction times.** The CTPA tasks trigger on the billing code CPT 71275, which is recorded by date only, at
    midnight. INSPECT's cohort file, which has the study times, is not part of the EHR release, so the trigger has not
    been matched against INSPECT's studies. The code is found in 15,604 of the 19,390 subjects (80%), on 23,639
    subject-days (INSPECT has 23,248 studies). The tasks skip the first day after the CTPA.
- **Date-only deaths.** INSPECT's deaths have dates but no times and are placed at 23:59:59, after any other event of
    that day (see above). Patients who die in hospital are therefore kept as samples of discharge-triggered tasks such
    as readmission, where they are negatives, and are counted as discharged in the length-of-stay tasks. About 1,400
    deaths (44%) fall on a discharge date.
- **Midnight times.** STARR-OMOP fills an unknown time of day with 00:00:00, and both conversions keep it, so a
    date-only event (most condition codes) sorts before every timed event of its day.
- **No ICU stays** until OMOP_MEDS emits `visit_detail` events (OMOP_MEDS issue #47).
- **Drug codes** end in the OMOP concept ID rather than the concept code (OMOP_MEDS issue #48), and drug and
    condition eras are extra events. No predicate uses them, but models see them.

## Sources

1. [INSPECT website](https://som-shahlab.github.io/inspect-website/)
2. [INSPECT paper (arXiv:2311.10798)](https://arxiv.org/abs/2311.10798), NeurIPS 2023 Datasets and Benchmarks
    Track
3. [INSPECT on Stanford AIMI](https://aimi.stanford.edu/datasets/inspect-Multimodal-Dataset-for-Pulmonary-Embolism-Diagnosis-and-Prognosis)
4. [OMOP_MEDS](https://github.com/rvandewater/OMOP_MEDS)
