# INSPECT (OMOP tables, converted with OMOP_MEDS)

## Description

[INSPECT](https://som-shahlab.github.io/inspect-website/) is a multimodal dataset from Stanford Medicine of 19,402
patients with 23,248 CT pulmonary angiography (CTPA) studies performed to diagnose pulmonary embolism (Huang et al.,
2023).[1][2] Its structured EHR data is distributed as STARR-OMOP tables, which MEDS-DEV supports as
[`INSPECT`](../INSPECT/README.md) in a conversion made with `meds_etl`. The tables are OMOP CDM **5.3**: the
`cdm_source` table says `v5.3.1`.

`INSPECT-OMOP` is the same OMOP tables (Redivis `shahlab/inspect_ehr`, version v1.2) converted to MEDS with
[OMOP_MEDS](https://github.com/rvandewater/OMOP_MEDS) 0.8.0, with `prefer_source=true` and
`midnight_is_unknown_time=auto`. Its subjects are the OMOP `person` table, more than 99.9% of INSPECT's patients.
Unlike `INSPECT`, it has an end event for every visit and ICU stay, so the tasks that predict at or after a hospital or ICU discharge can be extracted.

## Access Requirements

The same as for [`INSPECT`](../INSPECT/README.md#access-requirements): the de-identified dataset is available for
non-commercial research use under the INSPECT data use agreement.[1][3] The EHR tables are distributed through
Stanford's Redivis platform.

## Building the dataset

The build is pinned to **OMOP_MEDS 0.8.0** (`requirements.txt`; MEDS-Extract 0.9, MEDS 0.4.1), **OMOP CDM 5.3**,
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
    pip install 'OMOP_MEDS[redivis]==0.8.0'
    read -rs REDIVIS_API_TOKEN && export REDIVIS_API_TOKEN # paste the token; kept out of the shell history
    meds-extract-download spec=./inspect_download.yaml output_dir=$OMOP_DIR
    ```

    `spec=` takes a registered pipeline name, so a spec file needs an explicit path (`./inspect_download.yaml` or an absolute
    one).

    Or let step 2 download them: when `raw_input_dir` holds no `person` table and `REDIVIS_API_TOKEN` is set,
    `meds-dev-dataset` writes this spec to its build directory and runs `meds-extract-download` into
    `raw_input_dir` before converting. The token is read from the environment only.

2. Convert the tables. `meds-dev-dataset` installs the pinned OMOP_MEDS (`requirements.txt`) and runs the
    conversion:

    ```bash
    meds-dev-dataset dataset=INSPECT-OMOP output_dir=$MEDS_DIR raw_input_dir=$OMOP_DIR
    ```

    With `REDIVIS_API_TOKEN` exported and an empty (or new) `$OMOP_DIR`, the same command downloads the tables
    first.

    This is the same as running, with OMOP_MEDS 0.8.0 installed:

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

- Events at 00:00:00 drop from 17.6% (OMOP_MEDS 0.6.0) to 1.5%; 17.1% of the events are now at 23:59:59.
- `false`, the OMOP_MEDS default, reproduces `meds_etl`'s times and so `INSPECT`'s task counts, but leaks a date-only
    event into predictions made earlier the same day.

The conversion splits subjects at random 80/10/10 into `train`, `tuning` and `held_out`. INSPECT's official splits
are defined per CTPA study in its cohort file, which is distributed with the images rather than with the EHR tables.

## Supported Tasks

`INSPECT-OMOP` supports 135 tasks. A task lists this dataset when it is definable, every split (`train`, `tuning`,
`held_out`) of its ACES 0.8.2 cohort has at least 10 positive and 10 negative labels (the rule the other datasets
follow, #419), and its label doesn't depend on ordering a date-only death against a hospital or ICU stay boundary on
the same day (see Caveats). The listed tasks are:

- the 7 INSPECT benchmark tasks predicted at a CTPA (`mortality/fixed_horizon/*_after_ctpa`,
    `readmission/after_ctpa/*`, `new_diagnosis/after_ctpa/pulmonary_hypertension_365d`). See
    [`INSPECT`](../INSPECT/README.md#supported-tasks) for how they map to the paper's tasks. Their prediction time
    here is the end of the visit the CPT 71275 billing code belongs to, and the start of the CTPA day on `INSPECT`
    (see Caveats), so they have 35% more samples than on `INSPECT`;
- 32 more tasks that `INSPECT` also supports: 26 `disease_progression` tasks,
    `new_diagnosis/after_admission/pulmonary_embolism_90d` and 5 of the 7
    `mortality/fixed_horizon/*_after_first_24h_of_icu` tasks. Before the per-split rule, the 7 ICU tasks and 13
    `disease_progression` tasks gave the same counts on both conversions; the other `disease_progression` tasks differ
    by less than 2% of their samples, and `pulmonary_embolism_90d` had 10% more positives, because date-only and
    billing diagnoses of a stay now come after its admission (counted before the task left out admissions with an
    embolism in the first 24 hours);
- 88 tasks that need `hospital_discharge`, which `INSPECT` can't define: 11 `abnormal_lab`, 3 hospital length of
    stay, 5 hospital readmission, and 69 new-diagnosis-after-discharge tasks;
- 8 more ICU tasks, which need `icu_discharge` or `hospital_discharge`: 2 ICU length of stay, 2 ICU transfer, 2 ICU
    readmission, ICU decompensation, and `abnormal_lab/blood_chemistry/metabolic_acidosis/first_24h`.

Definable but not listed:

- **Fewer than 10 positives or negatives in a split** (35 tasks; 6 more were deleted, as no dataset was left on them,
    see #419): 25 `disease_progression` tasks, 8 `new_diagnosis/after_discharge_30d_blackout/*` tasks and
    `mortality/fixed_horizon/{1d,2d}_after_first_24h_of_icu`:
    `disease_progression/acute_lymphocytic_leukemia_mortality_730d`,
    `disease_progression/bladder_cancer_metastasis_1095d`,
    `disease_progression/bladder_cancer_mortality_1095d`,
    `disease_progression/chronic_lymphocytic_leukemia_mortality_1825d`,
    `disease_progression/chronic_myeloid_leukemia_mortality_1825d`,
    `disease_progression/cirrhosis_to_esophageal_varices_1095d`,
    `disease_progression/cirrhosis_to_liver_cancer_1095d`,
    `disease_progression/episodic_to_chronic_migraine_365d`,
    `disease_progression/gerd_to_barrett_esophagus_1825d`,
    `disease_progression/glaucoma_to_blindness_1825d`,
    `disease_progression/kidney_cancer_metastasis_730d`,
    `disease_progression/kidney_cancer_mortality_1095d`,
    `disease_progression/liver_cancer_metastasis_730d`,
    `disease_progression/liver_cancer_mortality_365d`,
    `disease_progression/melanoma_metastasis_730d`,
    `disease_progression/melanoma_mortality_1095d`,
    `disease_progression/myelodysplastic_syndrome_to_leukemia_730d`,
    `disease_progression/non_proliferative_to_proliferative_diabetic_retinopathy_1095d`,
    `disease_progression/ovarian_cancer_metastasis_1095d`,
    `disease_progression/ovarian_cancer_mortality_1095d`,
    `disease_progression/pancreatic_cancer_metastasis_730d`,
    `disease_progression/pancreatic_cancer_mortality_730d`,
    `disease_progression/psoriasis_to_psoriatic_arthritis_1825d`,
    `disease_progression/pulmonary_fibrosis_to_pulmonary_hypertension_1095d`,
    `disease_progression/rheumatoid_arthritis_to_interstitial_lung_disease_1825d`,
    `mortality/fixed_horizon/1d_after_first_24h_of_icu`,
    `mortality/fixed_horizon/2d_after_first_24h_of_icu`,
    `new_diagnosis/after_discharge_30d_blackout/bipolar_disorder_365d`,
    `new_diagnosis/after_discharge_30d_blackout/chronic_lymphocytic_leukemia_1825d`,
    `new_diagnosis/after_discharge_30d_blackout/myasthenia_gravis_1095d`,
    `new_diagnosis/after_discharge_30d_blackout/ovarian_cancer_1825d`,
    `new_diagnosis/after_discharge_30d_blackout/pancreatic_cancer_730d`,
    `new_diagnosis/after_discharge_30d_blackout/sarcoidosis_1825d`,
    `new_diagnosis/after_discharge_30d_blackout/schizophrenia_365d`,
    `new_diagnosis/after_discharge_30d_blackout/systemic_sclerosis_1825d`.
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
`Visit/OMOP4822460`), the concept of `INSPECT`'s `icu_admission`, for 15% of the subjects. Their times are
real (none at midnight), none ends before it starts, the median stay is 48 h, and 1.3% start within an hour after
another ICU segment of the same subject ended (unit transfers). The 7 ICU fixed-horizon mortality tasks give the same
counts as on `INSPECT`.

## How it differs from `INSPECT`

|                     | `INSPECT` (`meds_etl` conversion)                         | `INSPECT-OMOP` (this dataset)                                              |
| ------------------- | --------------------------------------------------------- | -------------------------------------------------------------------------- |
| Conversion          | `meds_etl.omop` 0.3.9.dev11, source concepts, MEDS 0.3.3  | OMOP_MEDS 0.8.0, `prefer_source=true`, MEDS 0.4.1                          |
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
- **Hospital stays** are the same admissions, of 70% of the subjects, on both conversions. Every one has a
    discharge event, with the same length-of-stay distribution as the `end` column of the `INSPECT` conversion. No
    discharge comes before its admission, 0.7% are at the admission time, 8.5% of the stays last less than 24 hours,
    and the median stay lasts 4.1 days. Unlike in `EHRShot-OMOP`, same-day inpatient-class appointments are not
    counted as stays, because the source visit types tell them apart.
- **Event counts** are lower than in `INSPECT` for some codes, because MEDS-Extract drops exact duplicate events:
    by 0.1–0.5% for the lab predicates, and by 24% for CPT 71275, which is often billed twice for one study. The
    subjects with CPT 71275 are the same (80% of all subjects), but its subject-days differ (see Caveats).

## Changes in OMOP_MEDS 0.8.0

The build moved from OMOP_MEDS 0.7.0 to 0.8.0 (see
[Upgrading to 0.8.0](https://rvandewater.github.io/OMOP_MEDS/reference/upgrading/#upgrading-to-080)). The subjects,
the supported tasks and the stay, ICU and CTPA figures above are the same (ACES 0.8.2, both builds):

- **Billing copies without a visit** are dropped when a billing row with a visit has the same person, time and code:
    2.9% fewer procedure and 0.4% fewer condition events. CPT 71275 loses 0.3% of its events, so the 7 CTPA tasks
    have 0.06% fewer samples, at the same positive rates. The diagnosis predicates lose up to 2.4% of their events
    and match the same subjects. 19 listed `disease_progression` tasks keep their sample and positive counts but
    change up to 1% of their prediction times, and two other listed tasks change by less than 0.5% of their
    positives.
- **Provider specialty**: a provider whose specialty concept is 0 no longer gets
    `VISIT_SPECIALTY//None//No matching concept`, so there are 11% fewer visit events, and the events at 00:00:00
    fall from 1.9% to 1.5%. No predicate uses them.
- **`codes.parquet`** lists each code's ancestors in `parent_codes`.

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

Every predicate matches the same subjects as on 0.6.0. The lab and visit predicates match the same events (CPT 71275
has 2% fewer, as copies billed to the same visit merge); the diagnosis predicates' event counts change by −42% to
+18%, as billing and discharge diagnoses move to their visit's end, where identical events merge. What this changes
for the tasks (ACES 0.8.2, both conversions):

- **CTPA tasks.** CPT 71275 is a billing record, so the billing guard moves it to the end of the visit it is billed
    to: the end of an emergency visit, or the discharge of a hospital stay (32% of the samples), and for a date-only
    end to 23:59:59. A CTPA billed to both an emergency visit and the stay that follows likely gives two
    prediction times now, and the tasks have 35% more samples. The positive rates change little: mortality
    5.4 / 11.2 / 13.5% → 4.5 / 10.5 / 13.1%, pulmonary hypertension 12.0% → 13.8%. Readmission is 4.3 / 11.4 / 14.5% (0.6.0, which
    counted every `hospital_admission`: 13.5 / 29.8 / 35.9%).
- **Diagnoses during a stay.** Date-only diagnoses now come after their admission (23:59:59), and billing and
    discharge diagnoses at the discharge. Hospital-stay phenotyping gains positives (heart failure 13.0% → 20.1%,
    septicemia 8.5% → 14.0%), readmission after a heart-failure, kidney-disease, COPD or coronary-disease stay has
    1.6 to 1.9 times as many samples at about the same rate, and pulmonary embolism after admission has 10% more
    positives. Acute kidney failure during an ICU stay (new) has 10.8% positives: a billed diagnosis now counts at the
    hospital discharge, after the ICU stay.
- **Diagnoses on the discharge day** now come after the discharge. The new-diagnosis-after-discharge tasks without
    a blackout gain 2–8% positives; with the 30-day blackout, positives change by −2% to +7%.
- **Other listed tasks** change by less than 1% (lab tasks except metabolic acidosis, 3% fewer samples; length of
    stay; hospital readmission).
- No task loses its listing.

## Caveats

- **CTPA prediction times.** The CTPA tasks trigger on the billing code CPT 71275, which is recorded by date only.
    OMOP_MEDS' `billing_leak_guard` (on by default) times a billing record at the end of the visit it is
    billed to, so the prediction comes at the end of the emergency visit or hospital stay of the CTPA (32% of the
    samples are at a hospital discharge), or at 23:59:59 of the CTPA day for a date-only visit end. It therefore sees
    the scan's own results and the diagnoses of that visit. On `INSPECT` (`meds_etl`, midnights kept) the trigger is
    at 00:00:00 of the CTPA day. A CTPA billed to two visits likely gives two prediction times: the code is found
    for 80% of the subjects, on 40% more subject-days than INSPECT has studies. INSPECT itself predicts at the study time,
    from its cohort file, which is not part of the EHR release, so the trigger has not been matched against
    INSPECT's studies. Building with `"overrides=['++stage_cfg.billing_leak_guard=false']"` keeps the code on the
    CTPA day (at 23:59:59). The tasks skip the first day after the CTPA.

- **Date-only deaths.** INSPECT's deaths have dates but no times and are placed at 23:59:59, after any other event of
    that day (see above). Patients who die in hospital are therefore kept as samples of discharge-triggered tasks such
    as readmission, where they are negatives, and are counted as discharged in the length-of-stay tasks. 44% of the
    deaths fall on a discharge date. Short-horizon mortality labels (`1d_after_first_24h_of_icu`, ICU
    decompensation) are only as precise as a date.

- **Midnight times.** With `auto`, a date-only event is placed at 23:59:59, after every timed event of its day. A
    prediction made during the day no longer sees a diagnosis coded that day, but a prediction at 23:59:59 (the CTPA
    tasks) sees the whole day, and a diagnosis coded on a discharge day counts as made after the discharge. Visit
    starts with an unknown time stay at 00:00.

- **Records after death.** Almost every decedent has some record more than 30 days after `MEDS_DEATH`: 3,082 of
    3,148 (aggregates of the local OMOP_MEDS 0.8.0 build, counts below 10 withheld). Nearly all of these records are
    administrative, not care:

    - the observation period ends exactly 60 days after death for nearly every decedent. This is STARR's documented
        rule, to allow for events such as final notes;
    - drug exposure end dates (79% of these decedents);
    - administrative encounters that start after death (58%): "History", "Orders Only", "Refill" and "Reconciled
        Outside Data". Of the records after death, 92% of the observations are in History encounters, 81% of the
        diagnoses in Orders Only encounters and 61% of the drug starts in Refill encounters;
    - LOINC note-type codes and observations (37%). 44% of the notes after death have no visit at all.

    Clinical records after death are rare. A lab result after death occurs for 1.2% of decedents, a clinical visit
    starting after death for 17 decedents, and a CTPA or an ICU stay after death for fewer than 10. STARR takes deaths
    from Epic only; the Social Security death file is only in the identified dataset. It shifts all of a patient's
    dates, death included, by one random offset, so the shift does not move records past a death. Death dates are
    therefore as reliable as Epic's. The practical risk is different: a diagnosis recorded in an Orders Only
    encounter after death (10–13% of decedents in the two STARR datasets) can serve as a trigger or a label in
    diagnosis-based tasks.

- **Diagnosis codes** are ICD-9-CM until September 2015 and ICD-10-CM from October 2015, so every diagnosis
    predicate names both. Until December 2026 the lists left out all codes without subcodes (hepatitis C without
    B18.2 and 070.54, for example), and 35 of 107 named one edition only, so that their labels partly told the year.
    Results of tasks that read one of the corrected predicates are not comparable with results from before.

- **Provider specialty** (`VISIT_SPECIALTY//...`) is the visit provider's specialty, written at the visit start.

## Sources

1. [INSPECT website](https://som-shahlab.github.io/inspect-website/)
2. [INSPECT paper (arXiv:2311.10798)](https://arxiv.org/abs/2311.10798), NeurIPS 2023 Datasets and Benchmarks
    Track
3. [INSPECT on Stanford AIMI](https://aimi.stanford.edu/datasets/inspect-Multimodal-Dataset-for-Pulmonary-Embolism-Diagnosis-and-Prognosis)
4. [OMOP_MEDS](https://github.com/rvandewater/OMOP_MEDS)
