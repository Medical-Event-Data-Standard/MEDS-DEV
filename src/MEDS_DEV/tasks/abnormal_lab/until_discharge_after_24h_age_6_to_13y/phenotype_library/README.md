# OHDSI PhenotypeLibrary Phenotypes: abnormal lab results within the stay, children aged 6 to 13

2 tasks from [OHDSI PhenotypeLibrary](https://github.com/OHDSI/PhenotypeLibrary) lab cohorts: the first abnormal result of the lab recorded after hour 24 of a hospital admission and at or before the end of that stay, predicted at hour 24, for children aged 6 to 13 years at the admission. They are [`until_discharge_after_24h/phenotype_library`](../../until_discharge_after_24h/phenotype_library/README.md) (same windows, cohorts and thresholds) with an age band, for a paediatric dataset. The code lists were reviewed by LLM reviewers (a first pass and an adversarial pass), with no human terminology review: treat every list as a reviewed draft, not as a validated phenotype.

## OHDSI review status

None of these 2 cohorts has been accepted in OHDSI's peer review. OHDSI's peer review is voluntary, and the library records a status per cohort (`status` in [`inst/Cohorts.csv`](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/Cohorts.csv)). Tasks by the status of their cohort: 2 `pending peer review`. The table in section "Tasks" gives it per task. The status is about OHDSI's full cohort definition, not about the task: a task has its own windows and code lists and applies few or none of the cohort's other rules, so an accepted cohort does not make the task a reviewed one.

## Why age 6

The cohorts' cut-off is 40 U/L for ALT and AST, an adult value. A task uses it only at ages where a published paediatric reference puts it above the upper reference limit. Li X et al., *Establishment of age- and gender-specific pediatric reference intervals for liver function tests in healthy Han children*, World J Pediatr 2018;14(2):151-159, [PMC5920009](https://pmc.ncbi.nlm.nih.gov/articles/PMC5920009/), Table 2 (1,394 healthy Han children aged 2-14): upper limits for ALT 24 (2 y), 23 (3-\<6 y), 19 (7-\<10 y), 25 F / 35 M (11-\<14 y) U/L; for AST 49 (2 y), 44 (3-\<5 y), 40 (6 y), 35 F / 39 M (7-\<12 y), 26 F / 36 M (13-\<14 y) U/L. So above 40 U/L is abnormal for both enzymes from age 6 (for AST at exactly the limit at age 6); below 6, AST's limit is higher, and the study has no children under 2. One band for both tasks, ending where the study ends: adolescents (14 and older) are left out because the reference does not cover them and some adult references put the male ALT limit at 50 U/L. Age 6 falls between the published ALT bands (3-\<6 y: 23, 7-\<10 y: 19 U/L). 40 U/L is 1.0 to 2.1 times the upper limits above, so a positive is a larger relative elevation than in adults.

## Windows

As in [`until_discharge_after_24h/phenotype_library`](../../until_discharge_after_24h/phenotype_library/README.md), plus:

| Window | Span                                              | Requirement                                                                           |
| ------ | ------------------------------------------------- | ------------------------------------------------------------------------------------- |
| `age`  | 5113 to 2192 days before the admission, inclusive | a `meds_birth` (`MEDS_BIRTH`) record: the child is 6 to 13 years old (2192-5113 days) |

## Dataset notes

- PICdb results are stamped at specimen collection; results came back 4 to 12 hours later (PICdb-L008), so a result collected before hour 24 can be an input although not yet known then.

- Requiring the birth record also drops admissions without one and newborns admitted before their recorded time of birth (PICdb-T003).

- Every PICdb admission includes an ICU stay (PICdb-L007): the cohort is critically ill children.

- PICdb ALT meets the listing rule at its edge: its tuning split has exactly 10 positive rows (train 117, held_out 17). Expect wide uncertainty on tuning.

- PICdb ALT uses item 5026 only: the dry-slide ALT (item 5195) runs higher across its range (median 32 vs 20 U/L), a method offset for which the reference above does not hold (code-list review).

- PICdb was screened as PICdb-MEDS 0.3.0; MEDS-DEV pins 0.2.0 (0.3.0 changed code descriptions only).

- The label runs to the end of the stay, so the remaining length of stay alone predicts it well (AUROC 0.76-0.78 here).

## Datasets not listed

All other datasets: the unrestricted tasks in `until_discharge_after_24h/phenotype_library` are their definition.

## Tasks

| Task                                      | Cohort                                                                                                               | OHDSI status        | PICdb                            |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------- | ------------------- | -------------------------------- |
| `alt_elevated`                            | [702](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/702.json) | pending peer review | listed (patients undetermined) † |
| `aspartate_aminotransferase_above_40_u_l` | [703](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/703.json) | pending peer review | listed (patients undetermined) † |

Cells: `listed` (at least 10 positive and 10 negative rows in every split, circe2aces screen at k=10 with ACES 0.8.2 semantics; confirmed with ACES itself), `listed (patients undetermined)` (the rows rule is met but whether every split has at least 10 positive subjects is k-suppressed), `below rule`, `no codes`, `-` not defined for this family.
