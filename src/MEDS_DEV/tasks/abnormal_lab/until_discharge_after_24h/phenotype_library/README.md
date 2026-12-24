# OHDSI PhenotypeLibrary Phenotypes: abnormal lab results within the stay

3 tasks from [OHDSI PhenotypeLibrary](https://github.com/OHDSI/PhenotypeLibrary) cohorts whose entry is a measurement with a value criterion: the first abnormal result of the lab recorded in the dataset after hour 24 of a hospital admission and at or before the end of that stay, predicted at hour 24. Each task is the within-stay version of the task of the same cohort in [`after_discharge/phenotype_library`](../../after_discharge/phenotype_library/README.md) (`<task>_1y`): same codes, same thresholds, same dataset removals; only the windows change. The code lists were reviewed by LLM reviewers, with no human terminology review: treat every list as a reviewed draft, not as a validated phenotype.

## OHDSI review status

None of these 3 cohorts has been accepted in OHDSI's peer review. OHDSI's peer review is voluntary, and the library records a status per cohort (`status` in [`inst/Cohorts.csv`](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/Cohorts.csv)). Tasks by the status of their cohort: 3 `pending peer review`. The table in section "Tasks" gives it per task. The status is about OHDSI's full cohort definition, not about the task: a task has its own windows and code lists and applies few or none of the cohort's other rules, so an accepted cohort does not make the task a reviewed one.

## Windows

| Window        | Span                                                            | Requirement                                                                          |
| ------------- | --------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| trigger       | `index_admission` (default: the dataset's `hospital_admission`) | one row per admission                                                                |
| `input`       | record start to hour 24, inclusive                              | no record of the outcome (`<x>_history`, the whole record) and no death              |
| `in_stay`     | admission to hour 24, inclusive                                 | no `stay_end` (`hospital_discharge` or death)                                        |
| `baseline`    | 24 hours before the admission to hour 24, inclusive             | at least one measurement of the lab (`<x>_measured`: the outcome's codes, any value) |
| `first_index` | record start to the admission, exclusive                        | no `earlier_index_in_stay` (default: matches nothing)                                |
| `target`      | after hour 24 to the next `stay_end`, inclusive                 | label: a result meeting the threshold                                                |

A positive is a result above the threshold after a measurement of the same lab in the first 24 hours (or the day before the admission) that was not above it. Stays without a recorded end give no row; records dated after the discharge never count. `first_index` changes nothing on the listed datasets: it lets a dataset whose admission predicate fires more than once per stay keep only the first (as an ICU trigger on eICU would need).

## Differences from the sibling `*/until_discharge_after_24h` tasks

The tasks share the window name and the label window with `blood_chemistry/*/until_discharge_after_24h` and `cbc/*/until_discharge_after_24h` (stay end = discharge or death; stays ending in the first 24 hours excluded), but differ in two ways:

1. **Whole-record history.** The siblings exclude an abnormal result in the first 24 hours only; these tasks exclude an abnormal result anywhere earlier in the record, as the after-discharge family does ("first recorded in the dataset"). On MIMIC-IV, 21% of the ALT rows are excluded only by an abnormal ALT more than 24 hours before the admission; on INSPECT-OMOP the whole-record exclusion removes 71% of the ALT rows. The cohort leans towards first admissions and patients with a sparse history.
2. **Baseline measurement.** ALT and INR are not routine: on MIMIC-IV 32% of eligible rows have no ALT by hour 24 (HiRID 58%, MIMIC-III-CareVue 64%), and without a baseline those rows give 24-54% of the ALT positives (19-40% are the first ALT ever recorded): a test ordered on suspicion rather than a new abnormality. The siblings' labs (sodium, creatinine, blood counts) are measured on almost every stay and do not need it.

## The remaining stay predicts the label

The label runs to the end of the stay, so a longer stay gives more chances of a positive. The remaining length of stay alone (from hour 24 to the stay end, not known at prediction time) gives an AUROC of 0.68-0.93 across the labels of the framing review of this family (labs, the fluoroquinolone task and diagnosis labels that were not kept), as it does for the sibling tasks (sodium: MIMIC-IV 0.83). For ALT and INR: MIMIC-IV 0.85, AUMCdb 0.93, HiRID 0.84, INSPIRE 0.86, INSPECT-OMOP 0.86, MIMIC-III-CareVue 0.79 (measured before the baseline requirement was added). Report a remaining-stay or length-of-stay baseline next to any model, and do not use features that reveal the discharge date.

## Dataset notes

- **ICU datasets**: on AUMCdb and HiRID the admission and the stay end are those of an ICU stay, and on SICdb the admission of an ICU case (the data hold the ICU stay only).
- **Results stamped at collection** (MIMIC-III-CareVue, NWICU, AUMCdb, HiRID, whose results sit at the sample time, HiRID-T007): a result that is not yet available at hour 24 can sit in the input window. This is the same for every MEDS-DEV lab task.
- **MOVER and NWICU** predicates carry an inclusive upper bound for their placeholder value (MEDS-DEV#685), as in the after-discharge family.
- **HiRID and Zigong** are not in the after-discharge lab tasks. Their predicates are written in this family's block: ALT and INR from HiRID's observation codes (dataset review) and Zigong's lab names (by hand), AST added later from the same sources. An independent LLM review of the four ALT and INR lists (analyte, specimen, unit and scale, values, missing codes) accepted all four unchanged; on Zigong it flagged one rare panel code for each of ALT and INR (`Liver function 3`, `Six items of coagulation`), each with fewer than 10 subjects, which were not added. The AST lists had a first pass and an adversarial pass and were accepted unchanged; Zigong's AST includes the AST of the cardiac enzyme panel ('Myocardial zymogram'), the same serum enzyme. Zigong was built and screened on Zigong-MEDS 0.7.0, while MEDS-DEV pins 0.5.0: the authoring guide records the lab codes as unchanged between them (Zigong-E001, Zigong-E002), but 0.5.0 itself was not built here. Zigong's cohort is selected on end-of-stay information (infection at discharge, Zigong-L001).
- Cells marked † take the outcome predicate from the reviewed domain candidates (the same review and removals), because the after-discharge task is not listed on that dataset; it is defined in this family's block.

## Datasets not listed

| Dataset      | Reason                                                                                                                           |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| ALOTT        | results are stamped 23:59:59 of the result date (ALOTT-S005), so hour 24 cannot be placed                                        |
| EHRShot-OMOP | Visit//IP boundaries are not hospital stays (nested and same-day inpatient visits)                                               |
| PICdb        | paediatric: the adult thresholds do not apply (PICdb-S002)                                                                       |
| CDSL         | date-only records (CDSL-S003), so hour 24 cannot be placed                                                                       |
| eICU         | the ETL dates every hospital discharge on 31 December, so the calendar date reveals the remaining stay (eICU-L001, eICU_MEDS#62) |
| MC-MED       | emergency department data: almost no record falls after hour 24 of a stay                                                        |

## Tasks

| Task                                      | Cohort                                                                                                               | OHDSI status        | MIMIC-IV                       | MIMIC-III-CareVue              | NWICU                          | MOVER                          | INSPIRE                        | INSPECT-OMOP                   | SICdb                          | AUMCdb                         | HIRID    | Zigong   |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------- | ------------------- | ------------------------------ | ------------------------------ | ------------------------------ | ------------------------------ | ------------------------------ | ------------------------------ | ------------------------------ | ------------------------------ | -------- | -------- |
| `alt_elevated`                            | [702](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/702.json) | pending peer review | listed (patients undetermined) | listed (patients undetermined) | listed (patients undetermined) | listed (patients undetermined) | listed (patients undetermined) | listed (patients undetermined) | listed (patients undetermined) | listed (patients undetermined) | listed † | listed † |
| `aspartate_aminotransferase_above_40_u_l` | [703](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/703.json) | pending peer review | listed (patients undetermined) | listed (patients undetermined) | listed (patients undetermined) | no codes                       | no codes                       | listed (patients undetermined) | listed (patients undetermined) | no codes                       | listed † | listed † |
| `inr_elevated`                            | [708](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/708.json) | pending peer review | listed (patients undetermined) | listed (patients undetermined) | excluded                       | listed (patients undetermined) | listed (patients undetermined) | below rule                     | listed (patients undetermined) | listed (patients undetermined) | listed † | listed † |

Cells: `listed` (at least 10 positive and 10 negative rows in every split, circe2aces screen at k=10 with ACES 0.8.2 semantics; a sample confirmed with ACES itself), `listed (patients undetermined)` (the rows rule is met but whether every split has at least 10 positive subjects is k-suppressed), `below rule`, `no codes` (no outcome list on that dataset), `excluded` (named in the task file with its reason), `-` not defined for this category.
