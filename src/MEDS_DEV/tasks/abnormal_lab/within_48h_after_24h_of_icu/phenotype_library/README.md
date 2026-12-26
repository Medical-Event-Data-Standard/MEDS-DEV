# OHDSI PhenotypeLibrary Phenotypes: abnormal lab results in the 48 hours after hour 24 of an ICU admission

3 tasks from [OHDSI PhenotypeLibrary](https://github.com/OHDSI/PhenotypeLibrary) lab cohorts: the first abnormal result of the lab recorded after hour 24 of the first ICU admission and at or before hour 72, predicted at hour 24, for patients still in that ICU stay and alive at hour 72. They are the fixed-window version of [`until_discharge_after_24h/phenotype_library`](../../until_discharge_after_24h/phenotype_library/README.md) (same cohorts, codes and thresholds) for a dataset whose stay end cannot define a label. The code lists were reviewed by LLM reviewers (a first pass and an adversarial pass), and the framing by an independent LLM reviewer, with no human review: treat every list as a reviewed draft, not as a validated phenotype.

## OHDSI review status

None of these 3 cohorts has been accepted in OHDSI's peer review. OHDSI's peer review is voluntary, and the library records a status per cohort (`status` in [`inst/Cohorts.csv`](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/Cohorts.csv)). Tasks by the status of their cohort: 3 `pending peer review`. The table in section "Tasks" gives it per task. The status is about OHDSI's full cohort definition, not about the task: a task has its own windows and code lists and applies few or none of the cohort's other rules, so an accepted cohort does not make the task a reviewed one.

## Why a fixed window

eICU-MEDS dates every hospital discharge on 31 December of the discharge year and places the stay before it (eICU-L001, eICU_MEDS#62), so the calendar date of the prediction time gives the remaining hospital stay. A label that runs to the discharge is then predicted by the date alone (eicu_full_0.5.0, k = 10: AUROC 0.71-0.76 for ALT, AST and INR from the days to 31 December, equal to the remaining stay's; added to the last result at hour 24 it raises a logistic model's AUROC by 0.08-0.15). The fixed window reduces this leak; it does not remove it: the date still gives the remaining hospital stay, which within the kept rows still relates to the label a little. See the table below. Do not use absolute-time or calendar features on eICU, and report a remaining-stay baseline next to any model.

| Label     | Framing                              | Calendar alone | Last result | Last result + calendar | Increment |
| --------- | ------------------------------------ | -------------- | ----------- | ---------------------- | --------- |
| ALT > 40  | to hospital discharge                | 0.752          | 0.644       | 0.790                  | +0.146    |
| ALT > 40  | this task (48 h, ICU stay continues) | 0.480          | 0.696       | 0.688                  | -0.008    |
| AST > 40  | to hospital discharge                | 0.748          | 0.626       | 0.778                  | +0.152    |
| AST > 40  | this task                            | 0.533          | 0.650       | 0.654                  | +0.004    |
| INR > 1.5 | to hospital discharge                | 0.716          | 0.686       | 0.762                  | +0.076    |
| INR > 1.5 | this task                            | 0.552          | 0.752       | 0.757                  | +0.005    |

AUROC on the tuning and held-out splits of logistic models fit on train with 20-bin one-hot terms for the last result at hour 24 and for the days to 31 December (eicu_full_0.5.0; rows built as in these tasks by a separate aggregate tool, k = 10). The limit set before the check: the calendar may add at most 0.02. A 48-hour window that continues to the hospital discharge instead of the ICU stay did not meet it for AST (+0.025).

## Windows

| Window        | Span                                                  | Requirement                                                                          |
| ------------- | ----------------------------------------------------- | ------------------------------------------------------------------------------------ |
| trigger       | `index_icu_admission` (the dataset's `icu_admission`) | one row per ICU admission                                                            |
| `first_index` | record start to the admission, exclusive              | no earlier ICU admission (`earlier_icu_admission`): the first ICU stay of the record |
| `input`       | record start to hour 24, inclusive                    | no record of the outcome (`<x>_history`, the whole record) and no death              |
| `in_stay`     | admission to hour 24, inclusive                       | no `stay_end` (`icu_discharge`, `hospital_discharge` or death)                       |
| `baseline`    | 24 hours before the admission to hour 24, inclusive   | at least one measurement of the lab (`<x>_measured`: the outcome's codes, any value) |
| `target`      | after hour 24 to hour 72, inclusive                   | no `stay_end`; label: a result meeting the threshold                                 |

Selection: unlike the to-discharge tasks, a row needs the patient in the same ICU stay and alive at hour 72. ICU discharges, hospital discharges and deaths between hours 24 and 72 drop the row; they are not negatives (in the to-discharge tasks a death after hour 24 ends the label window and the row stays). This removes most rows: for ALT on eICU 15,215 training rows remain of the 42,401 rows of the to-discharge framing. The ICU discharge ends the window because laboratory coverage differs on the ward (19 results per day after a unit stay vs 41 in units) and depends on the hospital; within an ICU stay, coverage is that of the unit.

## Dataset notes

- An eICU-MEDS subject is one hospital stay, so `first_index` keeps the first unit stay of the hospital stay. One patient's hospital stays can fall into different splits.
- The ICU admission can be to any unit type of eICU, including step-down units.
- eICU-MEDS was screened as 0.5.0; MEDS-DEV pins 0.4.0, which was not built here (0.5.0 changed medication-order timing and the time of `MEDS_DEATH`, not lab results).
- eICU lab codes are `LAB//RESULT//<labname>//<unit>` (ALT (SGPT) and AST (SGOT) in Units/L; PT - INR as a ratio). Results can be revised after first entry (eICU-Q001).

## Datasets not listed

All other datasets: the to-discharge tasks in `until_discharge_after_24h/phenotype_library` are their definition. eICU is not listed there because of the leak above.

## Tasks

| Task                                      | Cohort                                                                                                               | OHDSI status        | eICU     |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------- | ------------------- | -------- |
| `alt_elevated`                            | [702](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/702.json) | pending peer review | listed † |
| `aspartate_aminotransferase_above_40_u_l` | [703](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/703.json) | pending peer review | listed † |
| `inr_elevated`                            | [708](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/708.json) | pending peer review | listed † |

Cells: `listed` (at least 10 positive and 10 negative rows in every split, circe2aces screen at k=10 with ACES 0.8.2 semantics; confirmed with ACES itself), `listed (patients undetermined)` (the rows rule is met but whether every split has at least 10 positive subjects is k-suppressed), `below rule`, `no codes`, `-` not defined for this family.
