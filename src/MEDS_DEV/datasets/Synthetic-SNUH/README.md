# Synthetic-SNUH

## Description

Synthetic-SNUH v4 holds synthetic electronic health records for 10,000 virtual patients modelled on Seoul
National University Hospital (SNUH), 2021–2025, as OMOP CDM 5.4 tables (CSV, Parquet) and HL7 FHIR R4
resources (KR Core 1.0.2). It was generated only from anonymised aggregate statistics of the hospital's OMOP
CDM and contains no real patient record. It has no clinical notes, vital signs, allergies, immunisations,
imaging or pathology, and is intended for building and testing software and AI agents, not for clinical
inference.[1] MEDS-DEV uses version 4.0.0.

## Access Requirements

Taken from [KHDP](https://khdp.net/database/data-search-detail/synthetic-snuh?version=4.0.0):

- **Access Policy**: Open access on KHDP, the Korean Health Data Platform
- **License (for files)**: CC BY-NC 4.0; the OMOP vocabulary concepts remain subject to their own licences

Download the OMOP CDM Parquet tables from KHDP and pass their directory as `raw_input_dir`:

```bash
meds-dev-dataset dataset=Synthetic-SNUH output_dir=$DATASET_DIR raw_input_dir=$PARQUET_DIR
```

## Supported Tasks

Synthetic-SNUH supports 36 tasks. Of the 261 MEDS-DEV tasks, 189 are definable on it. A task lists this dataset
when it is definable, its ACES 0.8.2 extraction has at least 10 positive and 10 negative samples, and its label
doesn't depend on ordering a death against a discharge on the same day. The cut-off of 10 is, for now, the one used
for the datasets being added. The listed tasks are:

- 12 next-result abnormal-lab tasks (hyperkalemia, hypoglycemia, hyponatremia, anemia, thrombocytopenia), which
    predict a lab's next result at every result, with the predicates of `EHRShot-OMOP`;
- 3 hospital length-of-stay tasks;
- 21 new-diagnosis-after-discharge tasks: `new_diagnosis/after_discharge/hyperlipidemia_1y` and 20
    `new_diagnosis/after_discharge_30d_blackout` tasks.

| Task                                                                                     | Samples | Positives |
| ---------------------------------------------------------------------------------------- | ------: | --------: |
| `abnormal_lab/blood_chemistry/hyperkalemia/next_result_mild_or_worse`                    |  11,552 |        48 |
| `abnormal_lab/blood_chemistry/hypoglycemia/next_result_mild_or_worse`                    |  12,807 |        47 |
| `abnormal_lab/blood_chemistry/hypoglycemia/next_result_moderate_or_worse`                |  12,807 |        14 |
| `abnormal_lab/blood_chemistry/hypoglycemia/next_result_severe`                           |  12,807 |        10 |
| `abnormal_lab/blood_chemistry/hyponatremia/next_result_mild_or_worse`                    |  10,632 |     2,961 |
| `abnormal_lab/blood_chemistry/hyponatremia/next_result_moderate_or_worse`                |  10,632 |       245 |
| `abnormal_lab/blood_chemistry/hyponatremia/next_result_severe`                           |  10,632 |        11 |
| `abnormal_lab/cbc/anemia/next_result_mild_or_worse`                                      |  17,956 |     4,531 |
| `abnormal_lab/cbc/anemia/next_result_moderate_or_worse`                                  |  17,956 |     2,388 |
| `abnormal_lab/cbc/thrombocytopenia/next_result_mild_or_worse`                            |  13,225 |     1,474 |
| `abnormal_lab/cbc/thrombocytopenia/next_result_moderate_or_worse`                        |  13,225 |       384 |
| `abnormal_lab/cbc/thrombocytopenia/next_result_severe`                                   |  13,225 |        25 |
| `length_of_stay/hospital/discharge_within_7d_after_48h`                                  |   1,780 |     1,286 |
| `length_of_stay/hospital/shorter_than_48h_after_24h`                                     |   2,019 |       239 |
| `length_of_stay/hospital/shorter_than_7d_after_24h`                                      |   2,019 |     1,327 |
| `new_diagnosis/after_discharge/hyperlipidemia_1y`                                        |   2,088 |        32 |
| `new_diagnosis/after_discharge_30d_blackout/asthma_1095d`                                |   2,143 |        19 |
| `new_diagnosis/after_discharge_30d_blackout/benign_prostatic_hyperplasia_1095d`          |     947 |        24 |
| `new_diagnosis/after_discharge_30d_blackout/breast_cancer_1825d`                         |   1,124 |        18 |
| `new_diagnosis/after_discharge_30d_blackout/chronic_ischemic_heart_disease_1825d`        |   2,123 |        27 |
| `new_diagnosis/after_discharge_30d_blackout/chronic_kidney_disease_1095d`                |   2,119 |        16 |
| `new_diagnosis/after_discharge_30d_blackout/chronic_obstructive_pulmonary_disease_1825d` |   2,152 |        10 |
| `new_diagnosis/after_discharge_30d_blackout/cirrhosis_1825d`                             |   2,134 |        10 |
| `new_diagnosis/after_discharge_30d_blackout/colorectal_cancer_1825d`                     |   2,132 |        16 |
| `new_diagnosis/after_discharge_30d_blackout/dyslipidemia_1095d`                          |   2,083 |        47 |
| `new_diagnosis/after_discharge_30d_blackout/epilepsy_365d`                               |   2,112 |        11 |
| `new_diagnosis/after_discharge_30d_blackout/glaucoma_1825d`                              |   2,123 |        22 |
| `new_diagnosis/after_discharge_30d_blackout/hypertension_1095d`                          |   2,121 |        13 |
| `new_diagnosis/after_discharge_30d_blackout/hypothyroidism_1095d`                        |   2,134 |        15 |
| `new_diagnosis/after_discharge_30d_blackout/liver_cancer_1825d`                          |   2,126 |        18 |
| `new_diagnosis/after_discharge_30d_blackout/lung_cancer_2190d`                           |   2,148 |        14 |
| `new_diagnosis/after_discharge_30d_blackout/macular_degeneration_1825d`                  |   2,137 |        14 |
| `new_diagnosis/after_discharge_30d_blackout/non_alcoholic_fatty_liver_disease_1095d`     |   2,130 |        16 |
| `new_diagnosis/after_discharge_30d_blackout/osteoarthritis_1825d`                        |   2,099 |        32 |
| `new_diagnosis/after_discharge_30d_blackout/osteoporosis_1825d`                          |   2,135 |        12 |
| `new_diagnosis/after_discharge_30d_blackout/type_2_diabetes_1095d`                       |   2,107 |        23 |

Definable but not listed:

- `mortality/in_hospital/{first_24h,first_48h}` and `mortality/next_24h/first_24h` have enough labels but depend on
    whether a death comes before or after a discharge. Both have only a date, so both are at 23:59:59: 43 of the 48
    deaths are at a discharge's time.
- 150 tasks have fewer than 10 positive samples (most have none or a few):
    - all 51 definable `disease_progression` tasks;
    - 69 new-diagnosis-after-discharge tasks, among them the 6 definable FoMoH tasks
        (`new_diagnosis/after_discharge/fomoh`, at most 5 positives);
    - the 9 readmission tasks;
    - the 13 other abnormal-lab tasks. The 10 `first_24h` and `until_discharge_after_24h` tasks label a lab after
        the first 24 hours of a stay, and Synthetic-SNUH places nearly every inpatient lab on the admission day. The
        other 3 are next-result tasks: hyperkalemia moderate or worse, hyperkalemia severe and anemia severe;
    - `mortality/post_discharge/32d` and the 3 mortality tasks after a CTPA (31 CTPAs, no death after one);
    - the 2 hospital-stay phenotyping tasks, `new_diagnosis/after_admission/pulmonary_embolism_90d` and
        `new_diagnosis/after_ctpa/pulmonary_hypertension_365d`.

Not definable (72 tasks):

- 26 tasks need ICU stays or blood pressure. The export has no `visit_detail` rows and no care sites, so ICU stays
    can't be identified, and it records no vital signs. `icu_admission`, `icu_discharge` and `map` are undefined.
- 46 tasks need a diagnosis that no condition in the export matches: Addison disease, Alzheimer disease, amyotrophic lateral sclerosis,
    Barrett esophagus, bipolar disorder, blindness, celiac disease, chronic lymphocytic leukemia, chronic migraine,
    Cushing syndrome, dementia, depression, diabetic foot ulcer, nephropathy and retinopathy, end-stage renal disease,
    generalized anxiety disorder, glioblastoma, hepatitis B, hidradenitis suppurativa, liver fibrosis, long COVID,
    melanoma, mild cognitive impairment, NASH, non-melanoma skin cancer, oropharyngeal cancer, ovarian cancer,
    palliative care, persistent atrial fibrillation, prediabetes, schizophrenia (also FoMoH's), thyroid cancer and
    vitamin B12 deficiency anemia. Their predicates are undefined.

### Predicates

- **Hospital stays** are the inpatient visits (`Visit//IP`): 2,211 stays of 2,007 subjects, with a median length
    of 4 days; 8.7% end on the admission day. Emergency visits (`Visit//ER`) are separate visits.
- **Labs** are the serum, plasma or blood LOINC codes of each analyte. Units are not recorded, but each code's median
    matches the task threshold's unit (see `predicates.yaml`).
- **Diagnoses.** Conditions are coded with their standard SNOMED concept. Their source codes are KCD-7 (the Korean
    ICD-10), and every SNOMED concept in the export comes from exactly one KCD-7 code. Each diagnosis predicate lists
    the SNOMED concepts whose KCD-7 code the ICD-10-CM predicate of the same name in `MIMIC-IV` matches (or, where
    `MIMIC-IV` doesn't define it, `NWICU` or `INSPECT-OMOP`). It therefore selects the same diagnoses that predicate
    would select from the source codes. The FoMoH at-risk and case predicates (`fomoh_*`) are made the same way
    from the `MIMIC-IV` ones. `celiac_disease`, `hyperlipidemia` and `systemic_lupus_erythematosus` are a
    SNOMED concept and its descendants, as in `EHRShot-OMOP`. Only concepts that occur in the export are listed.
- **CTPA** is the SNOMED procedure CT angiography of pulmonary arteries (16332841000119106).

## MEDS Transformation

[`OMOP_MEDS`](https://github.com/rvandewater/OMOP_MEDS) 0.7.0 converts OMOP CDM 5.3–5.5 into MEDS with
[MEDS-Extract](https://github.com/mmcdermott/MEDS_extract), registered as `spec=OMOP`.[2] Notable properties of
the conversion:

- **No times.** The export fills every `*_date` column and leaves every `*_datetime` column empty. Visits therefore
    start at 00:00 of their date, and every other event, visit ends included, is at 23:59:59, the latest time it
    can have happened. Events of the same code and value on the same day are kept once.
- **Codes** are `<vocabulary>//<concept code>` of the mapped (standard) concept, such as `LOINC//2160-0`, with
    `//start` and `//end` for visits (`Visit//IP`, `Visit//ER`, `Visit//OP`) and drug exposures, and `//start` for
    conditions. Units are not recorded.
- **No vocabulary relationships.** The export has no `concept_relationship` table, so `metadata/codes.parquet`
    describes each code from its concept but gives it no parent codes.
- **Birth and death** are `MEDS_BIRTH` (from year, month and day of birth) and `MEDS_DEATH` (48 subjects).

## Sources

1. Lee, [Synthetic-SNUH v4: synthetic OMOP CDM and KR Core FHIR records for 10,000 virtual
    patients](https://doi.org/10.23421/2026.03183), KHDP (2026)
2. [OMOP_MEDS ETL](https://github.com/rvandewater/OMOP_MEDS)
