# ALarms, Outcomes Telemetry with Timing (ALOTT)

## Description

ALOTT (ALarms, Outcomes Telemetry with Timing) is a pilot bedside-EMR database from two hospitals,
collected to support algorithms that predict emergency response team events. It pairs bedside
telemetry from 270 beds with electronic medical record data: admissions, diagnoses, ICU stays and bed
moves, labs, orders, medications and nursing flowsheets. MEDS-DEV uses the EMR tables only.[1]

## Access Requirements

Taken from [PhysioNet](https://physionet.org/content/alott/1.0.0/):

- **Access Policy**: Restricted access
- **License (for files)**: PhysioNet Restricted Health Data License Version 1.5.0
- **Data Use Agreement**: PhysioNet Restricted Health Data Use Agreement Version 1.5.0
- **Required training**: none

The ETL downloads the source files from PhysioNet. Set `DATASET_DOWNLOAD_USERNAME` and
`DATASET_DOWNLOAD_PASSWORD` to the credentials of an account with access before running it.

## Supported Tasks

ALOTT is listed for 36 tasks. On the full 1.0.0 release, built with ALOTT-MEDS 0.3.0 and extracted with
ACES 0.8.2, every split of each has at least 10 positive and 10 negative labels:

- **abnormal_lab** (11): `blood_chemistry/elevated_creatinine/first_24h`, `blood_chemistry/elevated_creatinine/until_discharge_after_24h`, `blood_chemistry/hyponatremia/first_24h`, `blood_chemistry/hyponatremia/until_discharge_after_24h`, `blood_chemistry/metabolic_acidosis/first_24h`, `cbc/anemia/first_24h`, `cbc/anemia/until_discharge_after_24h`, `cbc/leukocytosis/first_24h`, `cbc/leukocytosis/until_discharge_after_24h`, `cbc/thrombocytopenia/first_24h`, `cbc/thrombocytopenia/until_discharge_after_24h`
- **icu_transfer** (2): `in_hospital/first_24h`, `next_24h/first_24h`
- **length_of_stay** (5): `hospital/discharge_within_7d_after_48h`, `hospital/shorter_than_48h_after_24h`, `hospital/shorter_than_7d_after_24h`, `icu/discharge_in_2h_to_24h_hourly`, `icu/shorter_than_3d_after_24h`
- **mortality** (12): `decompensation/icu_hourly_24h`, `in_hospital/first_12h_of_icu`, `in_hospital/first_24h`, `in_hospital/first_24h_of_icu`, `in_hospital/first_48h`, `in_hospital/first_48h_of_icu`, `in_hospital/first_72h_of_icu`, `in_icu/first_24h`, `in_icu/first_24h_gap_2h`, `in_icu/first_24h_gap_4h`, `in_icu/first_24h_gap_6h`, `in_icu/first_24h_gap_8h`
- **new_diagnosis** (2): `after_admission/pulmonary_embolism_90d`, `after_discharge_30d_blackout/venous_thromboembolism_365d`
- **readmission** (4): `hospital/30d`, `hospital/30d_after_heart_failure_stay`, `icu/30d`, `icu/same_hospital_stay`

Four caveats apply:

- **Labs carry only a result date**, placed at 23:59:59, so the abnormal-lab tasks' 24 h windows act as
    calendar days: the input window holds the labs of the admission day and the target window those of the
    next day.
- **There is no birth date or age**, so the tasks' adult filter excludes no one.
- **Deaths are in-hospital only** (since ALOTT-MEDS 0.3.0; see [Deaths](#deaths)). The death time is the recorded
    discharge time, which can be a few hours early, as charting often goes on after it. A death in the ICU
    falls on its `ICU_DISCHARGE`, as the last ICU stay ends at the hospital discharge in nearly every deceased
    encounter that has one.
- **Follow-up ends with the patient's last ALOTT telemetry admission**, so the `new_diagnosis` and
    `readmission` labels only see later stays at the two ALOTT hospitals in 2018-2020.

Not supported:

- `mortality/post_discharge/32d` and the `mortality/fixed_horizon` tasks: the release records no deaths
    outside the hospital, so a death after discharge would be read as survival.
- `readmission/hospital_or_death/30d`: the same reason; deaths within 30 days of a discharge are not recorded.
- Tasks that look 3 years or more ahead, such as the 3-year and 6-year `new_diagnosis` tasks: the release covers
    September 2018 to November 2020, about 27 months.
- `mortality/next_24h/first_24h`: fewer than 10 positives in the tuning and held-out splits.
- `mortality/in_hospital/after_first_surgery`: no surgery predicates.
- `abnormal_lab/vital/hypotension/first_24h`: the EMR flowsheet has no blood pressure.

ALOTT has no demo, so the integration tests do not exercise these pairs.

## MEDS Transformation

[`ALOTT-MEDS`](https://github.com/rvandewater/ALOTT_MEDS) 0.3.0, pinned to its PyPI release in
`requirements.txt`, is a configuration-only [MEDS-Extract](https://github.com/mmcdermott/MEDS_extract)
pipeline, registered as `spec=ALOTT` for `meds-extract-run`. It transforms the EMR tables of the PhysioNet
release into MEDS and, as a last step, enriches `metadata/codes.parquet` with suMEDS; the telemetry is out
of scope. There is no public demo, so only `build_full` is provided.[2] Since 0.0.1 the ETL renamed
medication and order codes (`MEDICATION//START//<drug>//<dose unit>`, order ends `END` instead of `STOP`)
and diagnoses (`ICD//<edition>//<code>`), as listed under "Breaking changes" in its README. The predicates
below use none of these codes, and every predicate code has events in a full 0.3.0 build. 0.3.0 adds
in-hospital deaths as `MEDS_DEATH` and changes no other event. Notable
properties of the conversion:

- **Dates are shifted** by a random offset of up to 180 days in either direction per patient; the time of
    day is kept.
- **Admissions** are `HOSPITAL_ADMISSION//<type>//<source>` and `HOSPITAL_DISCHARGE//<destination>`. ICU
    stays are `ICU_ADMISSION` and `ICU_DISCHARGE`; the release does not say which unit.
- **No birth; in-hospital deaths only.** There is no `MEDS_BIRTH` event. The release records no death time,
    and no discharge destination says died; `MEDS_DEATH` sits at the discharge of each encounter with an
    Epic "DISCHARGE DECEASED PATIENT" order, whatever its status (681 subjects), so the tasks' default
    `death` predicate applies.
- **Labs** are `LAB//RESULT//<panel>//<component>`, timed at the end of the result date. The code carries
    no unit; the values are in US units (mg/dL, mmol/L, g/dL, K/uL). A chemistry panel reports each analyte
    under one of two component names, `BKR <ANALYTE>` or the plain name, and total CO2 as `CARBON DIOXIDE`
    or `CARBON DIOXIDE (CO2)`. The predicates list both names wherever a code occurs in at least 20
    subjects.

### Deaths

The release records no death time, and no discharge destination says died. The one death marker is the
Epic order "DISCHARGE DECEASED PATIENT" (`ORDER//ORDERED//Discharge//10228843`). Since ALOTT-MEDS 0.3.0
([ALOTT_MEDS#25](https://github.com/rvandewater/ALOTT_MEDS/issues/25),
[#26](https://github.com/rvandewater/ALOTT_MEDS/pull/26)), every stay with that order, whatever its status,
has a `MEDS_DEATH` at its `HOSPITAL_DISCHARGE` time, with the stay's `hadm_id`: 681 of the 29,771 stays
(2.3%). All but fewer than 10 of them are the patient's last stay. The discharge keeps its recorded
destination (mostly `UNK` or `Other`). Deaths after discharge, at home or elsewhere, are not recorded, and
the recorded discharge time can be a few hours before charting stops (see the ETL README, "Deaths").

## Changes in ALOTT-MEDS 0.3.0

The only output change from 0.2.0 is the `MEDS_DEATH` above: one new code and 681 events. Every other code
and its event count are the same as in 0.2.0. For the tasks this means:

- The `mortality/in_hospital` and `mortality/in_icu` tasks have positive labels and are listed (prevalence
    2.1-4.8%). On 0.2.0 every label was False.
- Tasks that exclude a death at or before their prediction time now drop the stays that end in death,
    which used to be negatives: `readmission/hospital/30d`, `readmission/hospital_or_death/30d`,
    `readmission/icu/30d`, `readmission/hospital/30d_after_heart_failure_stay`, the four listed
    `new_diagnosis/after_discharge_30d_blackout` tasks and, marginally,
    `new_diagnosis/after_admission/pulmonary_embolism_90d`. The other 19 tasks listed before 0.3.0 have
    the same sample and positive counts as on 0.2.0. No task crosses the listing rule.

## Sources

1. [ALOTT v1.0.0 on PhysioNet](https://physionet.org/content/alott/1.0.0/)
2. [ALOTT-MEDS ETL](https://github.com/rvandewater/ALOTT_MEDS)
