# OHDSI PhenotypeLibrary Phenotypes: abnormal lab results within the stay, predicted at the end of the day after admission

2 tasks from [OHDSI PhenotypeLibrary](https://github.com/OHDSI/PhenotypeLibrary) lab cohorts: the first abnormal result of the lab dated day 2 or later of a hospital admission (day 0 is the admission date) and at or before the end of that stay, predicted at the end of day 1, the day after the admission date (24 to 48 hours after the actual admission). They are [`until_discharge_after_24h/phenotype_library`](../../until_discharge_after_24h/phenotype_library/README.md) (same cohorts, thresholds, history and baseline rules) with the prediction time moved to the end of a day, for a dataset whose lab results carry only their date. The CDSL code lists hold every released code of the analyte that has values (serum and point-of-care). An LLM review (a first pass and an independent adversarial pass on aggregates of the full build, counts below 10 withheld; no human terminology review) accepted both lists unchanged: one serum code and one point-of-care code per enzyme, all in U/L (medians 33 and 30 U/L), no placeholder values, the threshold inside the released range (41% and 33% of results above 40 U/L), and `_measured` on the same codes. It flagged, without changing the lists: point-of-care AST reads higher than the serum AST on the few results that can be paired (it is dated day 0 or earlier, so it only feeds the history exclusion and the baseline, and never sets a label); the laboratory's upper limit is 33 U/L for women and 41 U/L for men, while the threshold is a fixed 40 U/L; results reported only as text above a limit (for example '> 700') are not counted (fewer than 10); and the `//UNK` codes of both enzymes, which carry no result, are left out. Treat every list as a reviewed draft, not as a validated phenotype.

**Pending.** CDSL meets the listing rule for ALT and AST, and its predicates are included, but CDSL is named in a `# Pending` comment and is not in `supported_datasets` until MEDS-DEV#698 (pin CDSL-MEDS 0.4.0) is merged. The pinned CDSL-MEDS 0.2.0 places the stay-level summaries `MECHANICAL_VENTILATION` and `INPATIENT_DIAGNOSIS` at the hospital admission, so any prediction made during the stay sees them (CDSL-E001); 0.3.0 moved them to the discharge. The tasks were screened on CDSL-MEDS 0.4.0, the version of that pin.

## OHDSI review status

None of these 2 cohorts has been accepted in OHDSI's peer review. OHDSI's peer review is voluntary, and the library records a status per cohort (`status` in [`inst/Cohorts.csv`](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/Cohorts.csv)). Tasks by the status of their cohort: 2 `pending peer review`. The table in section "Tasks" gives it per task. The status is about OHDSI's full cohort definition, not about the task: a task has its own windows and code lists and applies few or none of the cohort's other rules, so an accepted cohort does not make the task a reviewed one.

## Why the end of a day

CDSL places the hospital admission and discharge at 00:00 of their date, and lab results at their request date: a time of day exists only for emergency-department requests, on the day before the admission date and on the admission date itself. From the day after the admission date on, a result sits at 00:00 of its date (CDSL-T004). With a prediction time at hour 24 (00:00 of day 1), every result dated day 1 sits exactly at the prediction time, where ACES counts it as an input, although none of them was known at 00:00. At the end of day 1 (`t + 1d23h59m59s`), the results of days 0 and 1 are inputs and every result dated day 2 or later is strictly after the prediction time.

## Windows

As in [`until_discharge_after_24h/phenotype_library`](../../until_discharge_after_24h/phenotype_library/README.md), with hour 24 replaced by the end of day 1:

| Window        | Span                                                                      | Requirement                                                                          |
| ------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| trigger       | `index_admission` (default: the dataset's `hospital_admission`, at 00:00) | one row per admission                                                                |
| `input`       | record start to `t + 1d23h59m59s` (end of day 1), inclusive               | no record of the outcome (`<x>_history`, the whole record) and no death              |
| `in_stay`     | admission to the end of day 1, inclusive                                  | no `stay_end` (`hospital_discharge` or death): the discharge is dated day 2 or later |
| `baseline`    | 24 hours before the admission to the end of day 1, inclusive              | at least one measurement of the lab (`<x>_measured`: the outcome's codes, any value) |
| `first_index` | record start to the admission, exclusive                                  | no `earlier_index_in_stay` (default: matches nothing)                                |
| `target`      | after the end of day 1 to the next `stay_end`, inclusive                  | label: a result meeting the threshold, dated day 2 or later                          |

The discharge is also at 00:00 of its date, so results dated the discharge date share the discharge stamp and count; the label covers the results dated day 2 to the discharge date. Results dated after the discharge never count.

## The remaining stay predicts the label

As in the hour-24 family, the label runs to the end of the stay, so the remaining length of stay alone (from the end of day 1 to the discharge, not known at prediction time) predicts it: AUROC 0.79 for ALT and 0.77 for AST on CDSL. Report a remaining-stay or length-of-stay baseline next to any model, and do not use features that reveal the discharge date.

## Dataset notes (CDSL)

- **One stay per subject** (CDSL-M001): CDSL is one COVID-19 hospitalisation per subject with no earlier stays, so "first recorded in this dataset" means first in this stay, from the day before the admission date on.
- **Lab time is the request date** (CDSL-T004): a result is placed at the date the test was requested, not when it was reported. A result requested on day 1 is an input even if it came back on day 2.
- **Medication values**: the `MEDICATION//START//…` value is the average daily dose over the whole course (CDSL-L007), which is known only when the course ends. It is an input at the start of the course.
- **Deaths** are recorded only as a discharge to `Death`, at the 00:00 discharge stamp; a death dated day 0 or 1 excludes the admission like any stay end.
- A fixed 48-hour window after the end of day 1 (as in [`within_48h_after_24h_of_icu`](../../within_48h_after_24h_of_icu/phenotype_library/README.md)) does not meet the rule on CDSL for any lab (fewer than 10 positives in tuning or held_out).
- INR is below the rule on CDSL (fewer than 10 positives in tuning and held_out).

## Datasets not listed

All other datasets: the hour-24 tasks (`until_discharge_after_24h/phenotype_library` and the alternative framings next to it) are their definition. This prediction time is for CDSL's date-only lab results.

## Tasks

| Task                                      | Cohort                                                                                                               | OHDSI status        | CDSL    |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------- | ------------------- | ------- |
| `alt_elevated`                            | [702](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/702.json) | pending peer review | pending |
| `aspartate_aminotransferase_above_40_u_l` | [703](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/703.json) | pending peer review | pending |

Cells: `listed` (at least 10 positive and 10 negative rows in every split, circe2aces screen at k=10 with ACES 0.8.2 semantics; confirmed with ACES itself), `listed (patients undetermined)` (the rows rule is met but whether every split has at least 10 positive subjects is k-suppressed), `pending` (meets the rule; predicates included, dataset not yet in `supported_datasets`), `below rule`, `no codes`, `-` not defined for this family.
