# INSPIRE: a publicly available research dataset for perioperative medicine

## Description

The INSPIRE dataset is a publicly available research dataset in perioperative medicine, which includes approximately 130,000 cases (50% of all surgical cases) who underwent anesthesia for surgery at an academic institution in South Korea between 2011 and 2020. This comprehensive dataset includes patient characteristics such as age, sex, American Society of Anesthesiologists physical status classification, diagnosis, surgical procedure code, department, and type of anesthesia. It also includes vital signs in the operating theatre, general wards, and intensive care units (ICUs), laboratory results from six months before admission to six months after discharge, and medication during hospitalization. Complications include total hospital and ICU length of stay and in-hospital death.[1]

## Access Requirements

Taken from [PhysioNet](https://physionet.org/content/inspire/1.4.2/):

- **Access Policy**: Only credentialed users who sign the data use agreement can access the files.[1]
- **License**: Korea Credentialed Health Data License 1.0.0.[1]
- **Data Use Agreement**: Korea Credentialed Health Data Agreement 1.0.0; the data may be used for research purposes only.[1,2]
- **Required training**: CITI Data or Specimens Only Research.[1]
- **Agreement term**: Five years, automatically extended unless notice is given.[2]

## Supported Tasks

## MEDS transformation

The [`INSPIRE_MEDS`](https://github.com/rvandewater/INSPIRE_MEDS) ETL transforms the original INSPIRE data from PhysioNet into the Medical Event Data Standard (MEDS).

MEDS-DEV pins `INSPIRE-MEDS==1.4.0`, which registers the `INSPIRE` spec for MEDS-Extract's
`meds-extract-run`; `MEDS_extract-INSPIRE`, the complete build up to 1.0.0, is deprecated. Since 1.0.0 the
ETL renamed diagnoses (`ICD//<edition>//<code>`) and operation and anaesthesia intervals
(`OPERATION//START`, `OPERATION//END`, `ANESTHESIA//START`, `ANESTHESIA//END`), strips lab and vital units of
surrounding whitespace and adds `hadm_id` and `operation_id` columns. 1.3.0 and 1.4.0 rename no code; they
change when events are placed, as listed under "Breaking changes" in its README:

- **1.3.0:** `MEDS_BIRTH` is the operation date minus the age, which INSPIRE rounds to the nearest five years
    (about half a year later than in 1.2.0); `MEDS_DEATH` prefers the in-hospital death time over the
    registration date.
- **1.4.0:** an operation's ASA class, emergency flag, department, anaesthesia type and `OPERATION_DATE` are
    at its `OR_IN`, and its ICD-10-PCS code at its `OR_OUT`, no longer at 00:00 of the operation date. A
    diagnosis dated inside an admission is at that admission's `HOSPITAL_DISCHARGE`, as the INSPIRE team
    recommends; any other at 23:59:59 of its date. `VITALDB_CASE_ID` is no longer a static row, one per
    operation, which told every prediction how many operations a patient would have; the only static rows are
    `SEX//…` and `RACE//…`. `MEDS_DEATH` names its source in `text_value` (`in-hospital` or `registry`).

The predicates use no renamed code, and every one of the 98 predicate codes has events in a full 1.4.0
build (INSPIRE-MEDS 1.4.0 from PyPI, on INSPIRE 1.4.2).

## Caveats

- **ICU stays.** INSPIRE 1.4.2 links ICU stays to operations by patient only. Of its 15,977 ICU stays, 2,667
    (16.7%) begin neither during nor within 24 hours after an operation of the same admission, and 2,005 of
    those begin outside every admission in the release: most likely ICU stays of admissions without surgery,
    which the release leaves out. `ICU_ADMISSION` and `ICU_DISCHARGE` include them, so the 22 INSPIRE tasks
    that use `icu_admission` or `icu_discharge` (`icu_transfer/*`, `length_of_stay/icu/*`,
    `mortality/decompensation/icu_hourly_24h`, `mortality/fixed_horizon/*_after_first_24h_of_icu`,
    `mortality/in_hospital/first_*_of_icu`, `mortality/in_icu/*`, `readmission/icu/*`) include ICU stays that
    do not follow surgery. INSPIRE v1.5 links each stay to its operation and admission
    ([INSPIRE_MEDS#32](https://github.com/rvandewater/INSPIRE_MEDS/issues/32),
    [#45](https://github.com/rvandewater/INSPIRE_MEDS/issues/45)).
- **Diagnoses are dates.** A diagnosis has a date and no admission. One dated inside an admission shares the
    timestamp of its `HOSPITAL_DISCHARGE`: a task triggered at the discharge sees it in an input window with an
    inclusive end, never in a label window that starts after the trigger.
- **Deaths after discharge are registration dates.** Outside the hospital, `MEDS_DEATH` is 00:00 of the date
    the death was registered, a median of about 11 days after the death (`text_value` `registry`), so short
    post-discharge mortality windows miss some deaths. 2.1% of patients could not be linked to the registry and
    count as survivors; INSPIRE v1.5 adds a linkage column that can mark them
    ([INSPIRE_MEDS#43](https://github.com/rvandewater/INSPIRE_MEDS/issues/43)).
- **Records during surgery are coarse.** Vital signs and drug doses in the operating room are on a 5-minute grid,
    and the documentation does not say whether a value stands for the minutes before or after its time. INSPIRE
    replaces every vital sign with one of about 20 percentile values, and the lowest and highest 2.5% with the
    2.5th and 97.5th percentile. For the tasks during surgery (`*_next_5min_during_surgery`) this means: a mean
    pressure below 60 mmHg is only the step 58.5, and an oxygen saturation below 93% only the step 85 (the next
    is 95), so `hypoxemia_next_5min_during_surgery` has a harder threshold here than in its source.

## Sources

1. [INSPIRE PhysioNet Website](https://physionet.org/content/inspire/1.4.2/)
2. [Korea Credentialed Health Data License 1.0.0](https://physionet.org/content/inspire/view-license/1.4.2/)
