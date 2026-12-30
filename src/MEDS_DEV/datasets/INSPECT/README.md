# INSPECT: Integrating Numerous Sources for Prognostic Evaluation of Clinical Timelines

## Description

INSPECT is a multimodal dataset from Stanford Medicine of 19,402 patients with 23,248 CT pulmonary
angiography (CTPA) studies performed to diagnose pulmonary embolism. It pairs the CT images and radiology
report impressions with each patient's longitudinal structured EHR data, released as STARR-OMOP tables
(Stanford's research data repository in the OMOP Common Data Model).[1][2] MEDS-DEV uses only the
structured EHR modality.

## Access Requirements

Taken from the [INSPECT website](https://som-shahlab.github.io/inspect-website/) and
[Stanford AIMI](https://aimi.stanford.edu/datasets/inspect-Multimodal-Dataset-for-Pulmonary-Embolism-Diagnosis-and-Prognosis):

- **Access Policy**: The de-identified dataset is available under a data use agreement.[1][3]
- **Permitted use**: Non-commercial research use only.[1][3]
- **Distribution**: The EHR tables are distributed through Stanford's Redivis platform; the CT images
    through the Stanford AIMI shared datasets portal.[1][3]
- **Dataset DOI**: [10.71718/tme3-kj32](https://doi.org/10.71718/tme3-kj32).[3]

## Supported Tasks

INSPECT defines one diagnostic and seven prognostic tasks, all predicted at a CTPA study.[2][4] Their MEDS-DEV
counterparts:

| INSPECT task                                    | MEDS-DEV task                                          | Extractable from this release         |
| ----------------------------------------------- | ------------------------------------------------------ | ------------------------------------- |
| PE diagnosis (`pe_positive_nlp`)                | none                                                   | no: labels come from the CTPA reports |
| 1-month mortality (`1_month_mortality`)         | `mortality/fixed_horizon/30d_after_ctpa`               | yes                                   |
| 6-month mortality (`6_month_mortality`)         | `mortality/fixed_horizon/180d_after_ctpa`              | yes                                   |
| 12-month mortality (`12_month_mortality`)       | `mortality/fixed_horizon/365d_after_ctpa`              | yes                                   |
| 1-month readmission (`1_month_readmission`)     | `readmission/after_ctpa/30d`                           | yes                                   |
| 6-month readmission (`6_month_readmission`)     | `readmission/after_ctpa/180d`                          | yes                                   |
| 12-month readmission (`12_month_readmission`)   | `readmission/after_ctpa/365d`                          | yes                                   |
| 12-month pulmonary hypertension (`12_month_PH`) | `new_diagnosis/after_ctpa/pulmonary_hypertension_365d` | yes                                   |

- **Prediction times.** INSPECT predicts at the time of each CTPA study, taken from its cohort file
    (`inspect_cohort.csv`), which is distributed with the images, not with the EHR tables. This conversion only has
    the CTPA's billing code, CPT 71275 (`ct_pulmonary_angiography`), recorded by date. The tasks therefore predict
    at the start of the CTPA day and skip the first day after it. The code is found for about 80% of the subjects,
    with about as many subject-days as INSPECT has studies; subjects without it get no labels. These dates have not
    yet been matched against the cohort file.
- **Censoring.** INSPECT drops a case whose record ends before the horizon as censored (5-18% of the cases per task).
    MEDS-DEV tasks can't express that, and label such cases negative.
- **Readmission.** As in INSPECT, only admissions whose standard visit concept is Inpatient Visit (`Visit/IP`)
    count, through the `visit_ip_admission` predicate: the hospital encounters of `hospital_admission` that map to
    `Visit/IP`. Emergency-room-and-inpatient admissions (`Inpatient|Emergency|Hospital Encounter`, `Visit/ERIP`), the
    most common way in, don't count. The positive rates are 4.6%, 11.6% and 14.7% at 30, 180 and 365 days, against
    3.7%, 9.4% and 12.2% in Table 4 of the paper. INSPECT's labeler also counts inpatient-class appointments,
    anesthesia records and historical encounters mapped to `Visit/IP` when they are not single points in time; these
    are not admissions and are left out. Counting every `hospital_admission`, emergency admissions included, would
    give 13.5%, 29.8% and 36.0%.
- **Pulmonary hypertension** uses INSPECT's ICD code list (`pulmonary_hypertension_i27_416`), including chronic
    pulmonary embolism (I27.82), which gives 12.0% positives (Table 4: 11.7%); without I27.82 it would be 9.1%. As in
    INSPECT, an earlier diagnosis doesn't exclude a patient; about two thirds of the positives already had one.
- **Agreement with the paper.** On this conversion, the mortality and pulmonary hypertension tasks have positive
    rates within one percentage point of Table 4 of the paper (mortality 5.4%, 11.2% and 13.5% at 30, 180 and 365
    days, against 5.2%, 10.3% and 12.5%; about 1.5% more samples than the 23,248 studies), and, when records ending before the horizon
    are set aside as INSPECT does, censoring rates within about three percentage points.
- **PE diagnosis.** The labels come from an NLP model applied to the impressions of the CTPA reports, which are not
    in the EHR release (its note table has no text). They can't be expressed with ACES predicates; a PE diagnosis
    code after the CTPA is a different label.

The other MEDS-DEV tasks that list INSPECT need no discharge events. Tasks that exclude stays with a hospital or ICU
discharge shortly after admission can't be extracted: this conversion has no discharge events (see below), so
`predicates.yaml` leaves `hospital_discharge` and `icu_discharge` undefined rather than approximating them.

## MEDS Transformation

The INSPECT EHR data is distributed in OMOP form. The predicates target a conversion of the INSPECT STARR-OMOP
release with [`meds_etl`](https://github.com/Medical-Event-Data-Standard/meds_etl)'s `meds_etl_omop` (version
`0.3.9.dev11+gba0eec1`, MEDS 0.3.3), which prefers source concepts over standard ones and writes codes as
`<vocabulary_id>/<concept_code>`, e.g. `LOINC/2951-2`. They do not match a conversion with MEDS-Extract, which
writes codes such as `LOINC//2951-2` and adds `//start` and `//end` events. `build_full` is not automated
because the conversion has not been verified against a published `meds_etl` release, so convert the download
yourself and pass the MEDS directory as `dataset_dir`. The conversion does not write
`metadata/subject_splits.parquet`, so add one before training models.

The predicates were chosen from a privacy-preserving code summary made with
[suMEDS](https://github.com/rvandewater/suMEDS) (codes seen in at least 20 subjects, with per-code and per-unit
value statistics), without inspecting patient-level data. Notable properties of the conversion:

- **Hospital admissions** are the `visit_occurrence` events, coded with Stanford source visit concepts
    `STANFORD_VISIT/<patient class>|<admission type>|<encounter type>`. `hospital_admission` matches hospital
    encounters with an inpatient patient class (`Inpatient`, `Private (Gen/Acute) (I)`, `Ward (Gen/Acute) (I)`,
    `Intensive Care (IC)`, `Surgery Admit`) for any admission type. Observation, pre-admission, skilled-nursing,
    and historical (legacy-system) encounters are excluded, as are appointments, anesthesia records, and lab
    draws recorded under an inpatient class.

- **ICU admissions** are `visit_detail` unit segments with the standard concept `Visit/OMOP4822460` (OMOP
    concept 32037, "Intensive Care"). Several segments can belong to one ICU stay. `CMS Place of Service/OMOP4822038`
    ("Inpatient Cardiac Care Facility") is not counted as ICU care.

- **No discharge events.** `meds_etl.omop` keeps visit end times only in the `end` column of the visit's start
    event, which ACES can't use, and writes a separate end-of-visit event only from `discharged_to_concept_id`,
    for which the conversion has no events.

- **Birth and death** are `MEDS_BIRTH` and `MEDS_DEATH`, so the tasks' default predicates apply.

- **Labs and vitals** use LOINC codes measured directly in blood, serum, or plasma, with units equivalent to
    the task thresholds: creatinine `LOINC/2160-0`; sodium `LOINC/2951-2`, `LOINC/2947-0`; bicarbonate as total
    CO2 `LOINC/2028-9`; hemoglobin `LOINC/718-7`, `LOINC/30313-1`; WBC `LOINC/20584-9`; platelets `LOINC/777-3`;
    and mean blood pressure `LOINC/8478-0`. `LOINC/6690-2` (leukocytes) is excluded because part of its values
    are reported per uL rather than 10^3/uL.

- **Diagnosis codes** are ICD-9-CM until September 2015 and ICD-10-CM from October 2015, so every diagnosis
    predicate names both. Until December 2026 the lists left out all codes without subcodes (hepatitis C without
    B18.2 and 070.54, for example), and 35 of 107 named one edition only, so that their labels partly told the year.
    Results of tasks that read one of the corrected predicates are not comparable with results from before. The
    corrected tasks were run on `INSPECT-OMOP`, which holds the same records, and not on this conversion.

[`INSPECT-OMOP`](../INSPECT-OMOP/README.md), the same OMOP tables converted with OMOP_MEDS, has visit-end and
ICU-end events and supports the discharge-based and ICU tasks, with its own predicates.

## Sources

1. [INSPECT website](https://som-shahlab.github.io/inspect-website/)
2. [INSPECT paper (arXiv:2311.10798)](https://arxiv.org/abs/2311.10798), NeurIPS 2023 Datasets and Benchmarks
    Track
3. [INSPECT on Stanford AIMI](https://aimi.stanford.edu/datasets/inspect-Multimodal-Dataset-for-Pulmonary-Embolism-Diagnosis-and-Prognosis)
4. [INSPECT benchmark code](https://github.com/som-shahlab/INSPECT_public)
