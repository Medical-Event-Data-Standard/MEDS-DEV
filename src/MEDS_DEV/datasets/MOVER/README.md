# MOVER: Medical Informatics Operating Room Vitals and Events Repository (EPIC EMR)

## Description

MOVER holds the records of adult patients who had surgery at the University of California, Irvine (UCI) Medical
Center. Its EPIC dataset, recorded in the EPIC EHR system that the center used from 2017 to 2022, holds 39,685 patients
and 64,354 surgeries: the patient and the hospital stay of each surgery (admission, discharge and its disposition, ICU
flag), the operating room and anesthesia times, ASA class, primary procedure and anesthesia type, laboratory results,
medication orders and administrations, lines, drains and airways, perioperative events of the anesthesia record, the
visit diagnoses and the postoperative complications, and the flowsheet measurements: the anaesthesia machine's minute
data (blood pressure, heart rate, SpO2, ventilation) and the ward vital signs, intake and output, pain scores and
more.[1][2] MOVER also has a second EHR dataset (SIS) and waveforms, which MEDS-DEV does not use.

## Access Requirements

Taken from the [MOVER download page](https://mover.ics.uci.edu/download.html):

- **Access Policy**: Anyone can request the data by filling in and signing the "UCI-OR Data UCI Agreement" (name,
    email, phone number, date). Download credentials are sent by email once the email address is verified.
- **Terms**: Among other terms, signers agree not to attempt to identify any individual, not to redistribute the data,
    and, if they openly disseminate results, to contribute the code behind them to a repository open to the research
    community.
- **Download**: MOVER's download server takes the emailed credentials (HTTP Basic). MEDS-DEV's build command
    converts archives already downloaded: the EPIC EMR archive (`EPIC_EMR.tar.gz`, about 1.1 GB), unpacked, and the
    flowsheet archive (`Epic_flowsheets_cleaned.tar.gz`, about 10.7 GB), left packed next to the `EPIC_EMR` folder.
    Pass the `EPIC_EMR/EMR` folder as `raw_input_dir`. (MOVER-MEDS can also download both itself, see its README.)

The UCI Machine Learning Repository lists MOVER under [10.24432/C5VS5G](https://doi.org/10.24432/C5VS5G).[3]

## Supported Tasks

Every task was extracted with ACES 0.8.2 on a full build of the EPIC release with MOVER-MEDS 0.1.0 (`spec=MOVER`: the
EMR tables and the flowsheet measurements, 39,683 subjects). MOVER is listed on a task when the task yields at least 10
positive and 10 negative labels (the provisional cut-off used for the datasets being added), and its label means what
the task says on this data (see below). It is listed on these 87 tasks, seven of them new perioperative tasks (see
[Perioperative tasks](#perioperative-tasks)). Sample counts are rounded to the nearest 100; positive shares resting on
fewer than 20 positives are not shown.

| Task                                                                                     | Samples |       Positive |
| ---------------------------------------------------------------------------------------- | ------: | -------------: |
| `abnormal_lab/blood_chemistry/elevated_creatinine/first_24h`                             |  14,600 |           2.8% |
| `abnormal_lab/blood_chemistry/elevated_creatinine/until_discharge_after_24h`             |  28,900 |           4.4% |
| `abnormal_lab/blood_chemistry/hyperkalemia/next_result_mild_or_worse`                    | 286,000 |           2.6% |
| `abnormal_lab/blood_chemistry/hyperkalemia/next_result_moderate_or_worse`                | 286,000 |           1.5% |
| `abnormal_lab/blood_chemistry/hyperkalemia/next_result_severe`                           | 286,000 |          0.81% |
| `abnormal_lab/blood_chemistry/hypoglycemia/next_result_mild_or_worse`                    | 284,400 |          0.82% |
| `abnormal_lab/blood_chemistry/hypoglycemia/next_result_moderate_or_worse`                | 284,400 |          0.36% |
| `abnormal_lab/blood_chemistry/hypoglycemia/next_result_severe`                           | 284,400 |          0.15% |
| `abnormal_lab/blood_chemistry/hyponatremia/first_24h`                                    |  11,700 |          14.3% |
| `abnormal_lab/blood_chemistry/hyponatremia/next_result_mild_or_worse`                    | 301,400 |          31.0% |
| `abnormal_lab/blood_chemistry/hyponatremia/next_result_moderate_or_worse`                | 301,400 |           3.9% |
| `abnormal_lab/blood_chemistry/hyponatremia/next_result_severe`                           | 301,400 |          0.71% |
| `abnormal_lab/blood_chemistry/hyponatremia/until_discharge_after_24h`                    |  25,700 |          22.3% |
| `abnormal_lab/cbc/anemia/first_24h`                                                      |   4,800 |          50.7% |
| `abnormal_lab/cbc/anemia/next_result_mild_or_worse`                                      | 274,400 |          77.8% |
| `abnormal_lab/cbc/anemia/next_result_moderate_or_worse`                                  | 274,400 |          66.8% |
| `abnormal_lab/cbc/anemia/next_result_severe`                                             | 274,400 |           3.4% |
| `abnormal_lab/cbc/anemia/until_discharge_after_24h`                                      |  14,200 |          37.5% |
| `abnormal_lab/cbc/leukocytosis/first_24h`                                                |   9,400 |          18.6% |
| `abnormal_lab/cbc/leukocytosis/until_discharge_after_24h`                                |  22,000 |          21.7% |
| `abnormal_lab/cbc/thrombocytopenia/first_24h`                                            |  14,500 |           9.0% |
| `abnormal_lab/cbc/thrombocytopenia/next_result_mild_or_worse`                            | 248,300 |          25.4% |
| `abnormal_lab/cbc/thrombocytopenia/next_result_moderate_or_worse`                        | 248,300 |          11.7% |
| `abnormal_lab/cbc/thrombocytopenia/next_result_severe`                                   | 248,300 |           3.2% |
| `abnormal_lab/cbc/thrombocytopenia/until_discharge_after_24h`                            |  29,200 |          11.4% |
| `abnormal_lab/vital/hypotension/during_first_surgery`                                    |  44,500 |          61.7% |
| `abnormal_lab/vital/hypotension/during_first_surgery_severe`                             |  44,500 |          25.0% |
| `abnormal_lab/vital/hypotension/first_24h`                                               |   8,200 |          25.5% |
| `abnormal_lab/vital/hypotension/within_24h_after_first_surgery`                          |  24,500 |          31.2% |
| `abnormal_lab/vital/hypoxemia/within_24h_after_first_surgery`                            |  24,500 |           9.8% |
| `disease_progression/colorectal_cancer_metastasis_1095d`                                 |    ~600 | \<20 positives |
| `disease_progression/hypertension_to_chronic_kidney_disease_stage_3_1825d`               |  ~1,000 | \<20 positives |
| `length_of_stay/hospital/discharge_within_7d_after_48h`                                  |  24,100 |          74.2% |
| `length_of_stay/hospital/discharge_within_7d_after_first_surgery`                        |  47,600 |          88.0% |
| `length_of_stay/hospital/shorter_than_48h_after_24h`                                     |  33,800 |          28.7% |
| `length_of_stay/hospital/shorter_than_7d_after_24h`                                      |  33,800 |          74.1% |
| `mortality/in_hospital/after_first_surgery`                                              |  47,600 |          0.70% |
| `mortality/in_hospital/first_24h`                                                        |  33,800 |           1.1% |
| `mortality/in_hospital/first_48h`                                                        |  24,100 |           1.4% |
| `mortality/next_24h/first_24h`                                                           |  33,800 | \<20 positives |
| `new_diagnosis/after_admission/pulmonary_embolism_90d`                                   |  52,400 |          0.21% |
| `new_diagnosis/after_discharge/acute_myocardial_infarction_1y`                           |  51,700 |          0.04% |
| `new_diagnosis/after_discharge/essential_hypertension_1y`                                |  50,100 |          0.49% |
| `new_diagnosis/after_discharge/fomoh/type_2_diabetes_1y`                                 |   2,000 | \<20 positives |
| `new_diagnosis/after_discharge_30d_blackout/acute_myocardial_infarction_365d`            |  51,700 |          0.04% |
| `new_diagnosis/after_discharge_30d_blackout/amyotrophic_lateral_sclerosis_1825d`         |  51,900 | \<20 positives |
| `new_diagnosis/after_discharge_30d_blackout/aortic_aneurysm_1825d`                       |  51,700 |          0.05% |
| `new_diagnosis/after_discharge_30d_blackout/asthma_1095d`                                |  51,900 | \<20 positives |
| `new_diagnosis/after_discharge_30d_blackout/atrial_fibrillation_1825d`                   |  50,800 |          0.48% |
| `new_diagnosis/after_discharge_30d_blackout/benign_prostatic_hyperplasia_1095d`          |  25,900 |          0.18% |
| `new_diagnosis/after_discharge_30d_blackout/breast_cancer_1825d`                         |  25,400 |          0.08% |
| `new_diagnosis/after_discharge_30d_blackout/chronic_ischemic_heart_disease_1825d`        |  51,100 |          0.24% |
| `new_diagnosis/after_discharge_30d_blackout/chronic_kidney_disease_1095d`                |  49,400 |          0.66% |
| `new_diagnosis/after_discharge_30d_blackout/chronic_obstructive_pulmonary_disease_1825d` |  51,800 |          0.04% |
| `new_diagnosis/after_discharge_30d_blackout/cirrhosis_1825d`                             |  51,800 |          0.04% |
| `new_diagnosis/after_discharge_30d_blackout/colorectal_cancer_1825d`                     |  50,900 |          0.18% |
| `new_diagnosis/after_discharge_30d_blackout/crohn_disease_1095d`                         |  51,800 |          0.04% |
| `new_diagnosis/after_discharge_30d_blackout/depression_365d`                             |  51,800 |          0.05% |
| `new_diagnosis/after_discharge_30d_blackout/dyslipidemia_1095d`                          |  51,300 |          0.17% |
| `new_diagnosis/after_discharge_30d_blackout/epilepsy_365d`                               |  51,700 |          0.04% |
| `new_diagnosis/after_discharge_30d_blackout/glaucoma_1825d`                              |  51,900 | \<20 positives |
| `new_diagnosis/after_discharge_30d_blackout/heart_failure_1095d`                         |  51,300 |          0.30% |
| `new_diagnosis/after_discharge_30d_blackout/hip_fracture_365d`                           |  51,400 |          0.06% |
| `new_diagnosis/after_discharge_30d_blackout/hypertension_1095d`                          |  50,100 |          0.65% |
| `new_diagnosis/after_discharge_30d_blackout/hypothyroidism_1095d`                        |  51,800 |          0.07% |
| `new_diagnosis/after_discharge_30d_blackout/inflammatory_bowel_disease_1095d`            |  51,700 |          0.07% |
| `new_diagnosis/after_discharge_30d_blackout/intracranial_hemorrhage_365d`                |  51,200 |          0.08% |
| `new_diagnosis/after_discharge_30d_blackout/iron_deficiency_anemia_365d`                 |  51,700 |          0.05% |
| `new_diagnosis/after_discharge_30d_blackout/liver_cancer_1825d`                          |  51,700 |          0.05% |
| `new_diagnosis/after_discharge_30d_blackout/lung_cancer_2190d`                           |  51,900 |          0.06% |
| `new_diagnosis/after_discharge_30d_blackout/osteoarthritis_1825d`                        |  51,200 |          0.24% |
| `new_diagnosis/after_discharge_30d_blackout/peripheral_artery_disease_1825d`             |  51,400 |          0.33% |
| `new_diagnosis/after_discharge_30d_blackout/pneumonia_365d`                              |  51,800 |          0.05% |
| `new_diagnosis/after_discharge_30d_blackout/sleep_apnea_1095d`                           |  51,800 |          0.06% |
| `new_diagnosis/after_discharge_30d_blackout/stroke_365d`                                 |  51,000 |          0.13% |
| `new_diagnosis/after_discharge_30d_blackout/thyroid_cancer_1825d`                        |  51,600 |          0.07% |
| `new_diagnosis/after_discharge_30d_blackout/type_2_diabetes_1095d`                       |  51,100 |          0.33% |
| `new_diagnosis/after_discharge_30d_blackout/ulcerative_colitis_1095d`                    |  51,800 | \<20 positives |
| `new_diagnosis/after_discharge_30d_blackout/venous_thromboembolism_365d`                 |  51,600 |          0.11% |
| `new_diagnosis/sliding_monthly/end_stage_renal_disease`                                  |  32,500 |           2.3% |
| `phenotyping/hospital_stay/heart_failure`                                                |  52,400 |          0.94% |
| `phenotyping/hospital_stay/septicemia`                                                   |  52,400 |           1.0% |
| `postoperative_complication/in_hospital/after_first_surgery`                             |  47,600 |           2.6% |
| `readmission/hospital/30d`                                                               |  52,000 |           4.9% |
| `readmission/hospital/30d_after_chronic_kidney_disease_stay`                             |   2,000 |           9.2% |
| `readmission/hospital/30d_after_coronary_artery_disease_stay`                            |    ~600 |           5.1% |
| `readmission/hospital/30d_after_heart_failure_stay`                                      |    ~500 |           6.9% |

What the labels mean on MOVER:

- **Only surgical stays are recorded.** Every hospital stay in MOVER holds a surgery, so a readmission
    (`readmission/hospital/*`) is a later stay at UCI with a surgery, and stays without one are missed.
- **Diagnoses are the visit diagnoses of those stays**, ICD-9-CM codes placed at the hospital discharge. Which diagnoses
    are recorded with a surgery varies, so few diagnoses are recorded. The patient's diagnosis history
    (`patient_history`) and billing codes (`patient_coding`) have no time; MOVER-MEDS's opt-in spec `MOVER_with_billing`
    places them at each subject's last event, where they would reveal every later diagnosis of the record, so MEDS-DEV
    uses the default spec and no predicate reads them. A new-diagnosis label is positive when a later surgical stay
    records the diagnosis; an earlier stay that did not record it does not show that it was new. The positive shares of
    the `new_diagnosis/*` and `disease_progression/*` tasks are therefore low, and these tasks are better read as
    "recorded at a later surgery".
- **Deaths are in-hospital only**, at the hospital discharge whose disposition is `Expired` or `Coroner`. In-hospital
    mortality and length-of-stay labels are well defined; a death counts as a discharge in the length-of-stay tasks,
    as in the other datasets.
- **Labs are timed at the specimen collection**, since MOVER gives no result time, so a result is in the input
    before it was known. This affects every lab-based input and the `next_result` prediction times, which fall one
    minute before the collection.
- **Records extend beyond the stays.** The flowsheets hold clinic visits before and after the stays (about 2% of
    their events), so a record often goes on after its last discharge (median first-to-last event 31 days, against
    4.4 days for the EMR tables alone). They add follow-up for the tasks that need later events, such as
    `new_diagnosis/sliding_monthly/end_stage_renal_disease`, but no outcomes: deaths and diagnoses are still those of
    the surgical stays.
- **The first day of a stay often holds its surgery.** `abnormal_lab/vital/hypotension/first_24h` leaves out patients
    with a MAP below 65 mmHg in the first 24 hours of the stay, intraoperative readings included, so on MOVER its
    cohort is mostly of patients without intraoperative hypotension or whose surgery came later.

The predicates define everything 86 other tasks need, and they extract, but MOVER is not listed on them:

- **Fewer than 10 positives** (or negatives): 47 `disease_progression/*` tasks, 35 `new_diagnosis/*` tasks among
    them six of the seven FoMoH tasks, and `readmission/hospital/30d_after_chronic_obstructive_pulmonary_disease_stay`.
    `mortality/post_discharge/32d` has fewer than 10 positives too: MOVER records no deaths after discharge.
- **No follow-up after discharge:** `readmission/hospital_or_death/30d` has the same labels as
    `readmission/hospital/30d`, since a death after discharge is only recorded in a later stay, which is a
    readmission. `new_diagnosis/after_discharge_30d_blackout/all_cause_mortality_365d` would count only deaths in a
    later stay. Other datasets without follow-up after discharge are not listed on such tasks either.

The other 95 tasks need a predicate MOVER does not define:

- **ICU stays (25 tasks):** MOVER records an ICU stay only as a flag per surgery (`ICU_ADMISSION_FLAG//Yes`, whether
    the patient was admitted to an ICU during the stay), with no ICU times, so `icu_admission` and `icu_discharge` are
    undefined. The flag is placed at the hospital discharge; as `icu_admission` it would place every ICU admission at
    the end of the stay.
- **CT pulmonary angiography (7 tasks):** the INSPECT tasks.
- **Diagnosis groups (63 tasks)** that the MIMIC-IV predicates define with ICD-10-CM codes only, or not at all (for
    example prostate, bladder and kidney cancer, melanoma, Parkinson disease, rheumatoid arthritis). They can be added
    with ICD-9-CM codes, but few would reach 10 positives.

MOVER has no public demo, so the integration tests do not exercise these pairs.

### Perioperative tasks

MOVER is a surgical dataset, so seven tasks predict from the first surgery of a hospital stay. Two predict when the
patient enters the operating room (`surgery_start`, MOVER's `OR_IN`):

- `abnormal_lab/vital/hypotension/during_first_surgery`: intraoperative hypotension, a mean arterial pressure below
    65 mmHg (cuff or arterial line) before the exit from the operating room, among the surgeries with a MAP reading
    there (93% of them).

- `abnormal_lab/vital/hypotension/during_first_surgery_severe`: the same with a MAP below 55 mmHg. A single reading
    below 65 mmHg occurs in most surgeries, so this variant separates the deeper hypotension that outcomes depend on
    most (Walsh et al., 2013).

Five predict when the patient leaves it (`surgery_end`, MOVER's `OR_OUT`):

- `abnormal_lab/vital/hypotension/within_24h_after_first_surgery`: a MAP below 65 mmHg in the next 24 hours.

- `abnormal_lab/vital/hypoxemia/within_24h_after_first_surgery`: an SpO2 below 90% in the next 24 hours.

- `mortality/in_hospital/after_first_surgery`: death before the hospital discharge.

- `length_of_stay/hospital/discharge_within_7d_after_first_surgery`: a discharge (or death) within 7 days of the end
    of the surgery; its negatives are the prolonged postoperative stays.

- `postoperative_complication/in_hospital/after_first_surgery`: a postoperative complication recorded before the
    hospital discharge (the `postoperative_complication` predicate: a category of the anesthesia postoperative
    complication record other than `None`, a missing value and `Administrative`).

The two 24-hour tasks keep the patients still in hospital 24 hours after the surgery (about half of them) and with a
reading of the vital sign in that time. ACES labels count events, so one reading below the threshold makes a positive:
the tasks cannot ask for a minimum duration. A cuff reading stands for one measurement cycle (usually 3 to 5 minutes),
an arterial-line value of the anaesthesia machine for about a minute. The `map` predicates take MAP from every flowsheet
template (the anaesthesia machine, ward charting and others) and leave out values below 20 mmHg, the artefacts of an
arterial line being zeroed or flushed; the `spo2` predicates take SpO2 from every template, without 0.

Only the first surgery of a stay is a prediction time, and the surgery must lie within a hospital stay. A stay whose
first surgery has no operating-room times (about a tenth of MOVER's surgeries have none; MOVER-MEDS places their events
at the start of anesthesia or at the end of the surgery date, capped at the discharge) gives no sample: the `surgery`
predicate, `PRIMARY_PROCEDURE//<name>`, marks every surgery at its time, and the stay before the predicted surgery must
hold none (2.7% of the stays with an operating-room surgery). The complication records, the visit diagnoses and the ICU
flag of a stay are placed at its discharge, after the prediction time, so they are never in the input. They are recorded
per surgery but have no time of their own, so the complications of the surgeries of one stay cannot be told apart: from
the first surgery, the label covers the complications of every surgery of the stay, and a later surgery would see the
earlier surgeries' complications in its label but not in its input. About 6% of the stays have no complication record at
all; they count as negatives. The ASA class is known at the start of the surgery and is in the input; fewer than 20
first surgeries are of class 6 (brain-dead organ donors, whose in-hospital death is certain), so they are kept.

These tasks may suit other perioperative datasets (INSPIRE records operation, anesthesia and ICU times and in-hospital
deaths), but only MOVER has been checked against them.

## MEDS Transformation

[`MOVER-MEDS`](https://github.com/HowieRosier/MOVER_MEDS) is a config-only
[MEDS-Extract](https://github.com/mmcdermott/MEDS_extract) pipeline, registered as `spec=MOVER`, with two pre-stages
(one writes the subject ids and the lab and medication names, the other streams the flowsheet archive into one row per
distinct measurement) and suMEDS post-stages that write units in UCUM and add ICD-9-CM and LOINC titles and parents to
`metadata/codes.parquet`.[4] It reads seven of the nine tables of the EPIC EMR archive and the flowsheet archive.
MEDS-DEV uses the default spec, `MOVER`; the opt-in spec `MOVER_with_billing` (billing codes and diagnosis history at
each subject's last event) is not used (see above). MOVER has no public demo, so only `build_full` is provided.

The predicates were chosen from a privacy-preserving code summary made with
[suMEDS](https://github.com/rvandewater/suMEDS) (codes seen in at least 20 subjects, with per-code value
percentiles), without inspecting patient-level data. Notable properties of the conversion:

- **Hospital stays** are `HOSPITAL_ADMISSION` and `HOSPITAL_DISCHARGE//<disposition>` (whose `numeric_value` is
    MOVER's length of stay in days). MOVER has no stay identifier; a stay is a patient and an admission time.
- **Surgeries** are `OR_IN` and `OR_OUT` (operating room entry and exit), `ANESTHESIA//START` and `ANESTHESIA//END`,
    `ASA//<class>`, `PRIMARY_PROCEDURE//<name>`, `PATIENT_CLASS//<name>` and `ANESTHESIA_TYPE//<name>`, each with the
    surgery's `LOG_ID` as `operation_id`. The events of the surgery itself sit at the entry to the operating room; a
    surgery without one (about a tenth) has them at the start of anesthesia, else at 23:59:59 of the surgery date
    capped at the discharge, with a `text_value` that says which. No predicate uses `ANESTHESIA_TYPE//<name>`.
- **Flowsheet measurements** are `MEASUREMENT//<template>//<display name>//<unit or UNK>` (blood pressures split
    into `SYSTOLIC` and `DIASTOLIC` parts), timed at the recording, with no `operation_id`. The vital-sign predicates
    (`map`, `spo2`) take every template the measurement is charted under.
- **Medication administrations** are `MEDICATION_ADMINISTRATION//<id>//<action>//<route>//<dose unit>` (the route is
    new in MOVER-MEDS 0.1.0); no predicate uses them.
- **Birth and death.** MOVER gives the age in whole years (capped at 90), so `MEDS_BIRTH` is the first admission
    minus that age plus half a year. `MEDS_DEATH` is a discharge disposition of `Expired` or `Coroner`, at the
    discharge time, so the tasks' default `birth` and `death` predicates apply.
- **Labs** are `LAB//<LOINC code>//<unit as recorded>`, timed at the specimen collection. Each lab predicate lists
    the LOINC codes measured in blood, serum or plasma in the threshold's unit (for example creatinine `2160-0` and
    `38483-4`; hemoglobin `30350-3`, the CBC's venous hemoglobin, and `718-7`; WBC `33256-9`; platelets `26515-7`);
    `THOUS/MCL` equals K/uL. Urine and body-fluid codes are left out.
- **Diagnoses** are dotted ICD-9-CM codes, `DIAGNOSIS//ICD//9CM//<code>`. The disease groups are the ICD-9-CM lists
    of the MIMIC-IV predicates, rewritten with the dot after the category.
- **Postoperative complications** are `POSTOP_COMPLICATION//<element>//<value>`, and **the ICU flag**
    `ICU_ADMISSION_FLAG//<Yes|No>`, both placed at the hospital discharge.
- **Dates are shifted** per patient by the dataset's authors; intervals within a patient are kept.

MEDS-DEV pins `MOVER-MEDS==0.1.0`, the first release on PyPI and the version the predicates and counts above were made
with. (Development builds before it stamped versions up to 0.5.0 into `metadata/dataset.json`.) It changes the codes of
the earlier development state 0.4 (flowsheet measurements, medication routes, surgery events of surgeries without
operating-room times, renumbered subjects after the repair of ids a spreadsheet had rewritten): the vital-sign
predicates and `surgery` match nothing on such a build, and its counts differ.

## Sources

1. Samad et al.,
    [Medical Informatics Operating Room Vitals and Events Repository (MOVER): a public-access operating room database](https://doi.org/10.1093/jamiaopen/ooad084),
    JAMIA Open 6(4), ooad084 (2023)
2. [MOVER website](https://mover.ics.uci.edu/)
3. [MOVER in the UCI Machine Learning Repository](https://doi.org/10.24432/C5VS5G)
4. [MOVER-MEDS ETL](https://github.com/HowieRosier/MOVER_MEDS)
