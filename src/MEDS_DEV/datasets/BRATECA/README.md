# BRATECA (Brazilian Tertiary Care Dataset)

## Description

BRATECA holds the admissions of adult patients with a prescription at 10 hospitals in two Brazilian states over
nine months of 2020-2021: 72,085 admissions of 52,995 patients in release 1.0. Its tables cover the admissions
(with demographics and the discharge motive), laboratory results, prescriptions and prescription items, and the
pharmacists' interventions flagged by NoHarm.ai's decision support. It was collected and deidentified by the
Institute for Artificial Intelligence in Healthcare (NoHarm.ai).[1][2]

## Access Requirements

Taken from [PhysioNet](https://physionet.org/content/brateca/1.0/):

- **Access Policy**: Credentialed users who sign the data use agreement
- **License (for files)**: PhysioNet Credentialed Health Data License 1.5.0
- **Data Use Agreement**: PhysioNet Credentialed Health Data Use Agreement 1.5.0
- **Required training**: CITI Data or Specimens Only Research

Release 1.1 (2022-07-14) changed only the access, to contributor review. The ETL downloads release 1.0 from
PhysioNet. Set `DATASET_DOWNLOAD_USERNAME` and `DATASET_DOWNLOAD_PASSWORD` to the credentials of an account with
access before running it.

## Supported Tasks

32 tasks, each with at least 10 positive and 10 negative labels in every split (`train`, `tuning`, `held_out`) on
a full BRATECA-MEDS 0.1.0 build of release 1.0, extracted with ACES 0.8.2:

- `abnormal_lab`: `first_24h` and `until_discharge_after_24h` of elevated creatinine, hyponatremia, anemia,
    leukocytosis and thrombocytopenia; `next_result_mild_or_worse`, `next_result_moderate_or_worse` and
    `next_result_severe` of hyperkalemia, hypoglycemia, hyponatremia, anemia and thrombocytopenia;
- `length_of_stay`: `hospital/discharge_within_7d_after_48h`, `hospital/shorter_than_48h_after_24h`,
    `hospital/shorter_than_7d_after_24h`;
- `mortality`: `in_hospital/first_24h`, `in_hospital/first_48h`, `next_24h/first_24h`;
- `readmission`: `hospital/30d`.

Not supported, because the release does not record what they need:

- ICU stays (`icu_transfer`, `length_of_stay/icu`, `mortality/in_icu`, the ICU mortality and readmission tasks,
    `abnormal_lab/blood_chemistry/metabolic_acidosis`). Prescriptions carry an intensive-care ward flag, but no
    ICU admission or discharge;
- diagnoses and procedures (`new_diagnosis`, `disease_progression`, the readmission tasks after a
    diagnosis-defined stay, the CTPA cohort);
- surgery and vital signs (`postoperative_complication`, `abnormal_lab/vital`);
- deaths after discharge (`mortality/post_discharge/32d`, `readmission/hospital_or_death/30d`).

There is no bicarbonate result among the laboratory exams.

Caveats:

- **Transfers count as readmissions.** 7,214 discharges have the motive `ALTA PARA INTERNAÇÃO` (discharged to an
    inpatient admission). Of the 11,384 discharges followed by an admission of the same patient within 30 days,
    3,955 are followed within an hour, and 3,956 have that motive (3,641 of them followed within a day). The
    readmission tasks, as defined, count these; the length-of-stay tasks measure the admission record, not the whole hospitalization.
- **Date-only discharges.** Hospital H10 records discharges as dates. The ETL places them at 23:59:59 of that
    date, so a length of stay at H10 is overstated by up to a day.
- **Deaths are in hospital only.** `MEDS_DEATH` is written at the discharge of every stay whose discharge motive
    is a death (óbito). Mortality labels mean "died before the end of this stay".
- **Children.** 2.5% of admissions are of patients under 18. The `first_24h` and `until_discharge_after_24h`
    abnormal-lab tasks exclude them through `MEDS_BIRTH`, which the release records as a date; the other tasks
    keep them.

## MEDS Transformation

[`BRATECA-MEDS`](https://github.com/rvandewater/BRATECA_MEDS) is a configuration-only
[MEDS-Extract](https://github.com/mmcdermott/MEDS_extract) pipeline, registered as `spec=BRATECA` for
`meds-extract-run`. It downloads the release into `raw_input_dir`, repairs a few malformed CSV records in a
pre-stage, builds the MEDS dataset and enriches `metadata/codes.parquet` with suMEDS.[3] `requirements.txt` pins
`BRATECA-MEDS==0.1.0`. There is no public demo, so only `build_full` is provided. Notable properties of the
conversion:

- **A subject is a patient within a hospital network.** The release's date anonymizer shifts all dates of a
    patient by one offset, so a patient's admissions share a timeline. Hospitals H1 to H7 share patient numbers;
    H8, H9 and H10 number their patients independently. The subject id is `10 * Patient_ID + network`, and the
    80/10/10 split is by subject, so all admissions of a patient are in one split.
- **Codes keep the hospitals' Portuguese names.** Labs are `LAB//<exam name>//<unit as recorded>`, with `UNK`
    where no unit was recorded. The predicates include the `UNK` codes whose values have the distribution of the
    named unit's. White cell and platelet counts are recorded per µL at most hospitals (11 K/uL is 11,000) and in
    thousands per µL (`mil/mm³`) at others; `predicates.yaml` sets each threshold in its code's unit. Most
    `LAB//Creatinina//UNK` results repeat a `LAB//Creatinina//mg/dL` result at the same time, and the
    `Leucócitos (Hemograma)` results repeat the `Leucócitos//UNK` results, so they are left out. Creatinine is
    never a trigger, so its repeats change no label.
- **Free text is not extracted** by the default spec used here.

## Sources

1. [BRATECA v1.0 on PhysioNet](https://physionet.org/content/brateca/1.0/)
    ([doi:10.13026/cmab-j041](https://doi.org/10.13026/cmab-j041))
2. Consoli et al., [BRATECA (Brazilian Tertiary Care Dataset): a Clinical Information Dataset for the Portuguese
    Language](https://aclanthology.org/2022.lrec-1.602), LREC 2022
3. [BRATECA-MEDS ETL](https://github.com/rvandewater/BRATECA_MEDS), release 0.1.0
