# Steinfeldt Disease Groups, First Diagnosis Within 1 Year of Discharge

One task per disease or disease group taken from the endpoints of Steinfeldt et al. (2025), _Medical history predicts
phenome-wide disease onset and enables the rapid response to emerging health threats_
([doi:10.1038/s41467-025-55879-x](https://doi.org/10.1038/s41467-025-55879-x)). Each task asks, at a hospital
discharge, whether the disease is recorded for the first time more than 1 day and at most 365 days later. This folder
adds the endpoints that no other task covers, mostly groups that span several ICD-10 categories, such as metastatic
cancer. The single categories are in [`delphi_1y`](../delphi_1y), whose template and rules are used here too.

Please cite the 2025 version. An article of the same title from 2024 (doi:10.1038/s41467-024-48568-8) is marked as
retracted by the journal.

## What differs from the source

- The source predicts the time to the first record after recruitment to UK Biobank (2006 to 2010) and evaluates the
    ranking within 10 years. Here a sample starts at a hospital discharge and the window is 1 year, because most
    hospital datasets do not follow patients for 10 years. Both are choices of MEDS-DEV.
- The source uses volunteers from the general population, and validates in All of Us. Here every patient
    had a hospital discharge.
- The source leaves out people with an earlier record of the endpoint. So do these tasks, but only the dataset's own
    records can show an earlier case. ICD codes for the disease in the past (`Z87.11`, personal history of peptic
    ulcer) count as an earlier record, never as the outcome; 8 diseases have one. Rows with a status do not list them
    yet.
- The source defines its endpoints as PheCode X phecodes; the column `source` names them. A group is matched here with
    all codes of the group, without codes for pregnancy, newborns, congenital disease, personal history and tumours of
    uncertain behaviour. A few lists are narrower: connective tissue disease has no myositis from other causes, and
    intestinal perforation has no perforated appendicitis, because ICD-9-CM does not tell it apart from appendicitis
    with peritonitis.
- ICD-9-CM and SNOMED codes are found as in `delphi_1y`. Three ICD-9-CM lists depart from the General Equivalence
    Mapping, because it does not match the titles of the codes: `pulmonary_hypertension` also counts 416.8 (which holds
    secondary pulmonary hypertension) as the outcome, `psychoactive_substance_abuse` counts all of 305.2 (cannabis
    abuse), and `membranous_nephropathy` has 582.1 (membranous) instead of 582.0 (proliferative).

## Which diseases are here

The endpoints of the source were reduced to 958 entries: one per ICD-10 category, and one per phecode that spans
several categories. They were sorted as follows:

| Entries                                                               | Number |
| --------------------------------------------------------------------- | -----: |
| Rows of `delphi_1y`, with any status                                  |    460 |
| Covered by another existing or proposed MEDS-DEV task                 |    199 |
| Symptoms, signs and laboratory findings                               |     82 |
| Congenital or lifelong conditions                                     |     54 |
| Catch-all groups or mixtures of unrelated diseases                    |     23 |
| Injuries and external causes                                          |     21 |
| Benign growths, mostly found by chance                                |     20 |
| Pregnancy and newborns                                                |     19 |
| Groups of which only an unspecific remainder is not covered elsewhere |     12 |
| Not a disease, such as a transplant or a device                       |      8 |
| No ICD-9-CM code of its own (aortic insufficiency)                    |      1 |
| In the table of this folder                                           |     59 |

"Covered" means the same disease, nearly the same codes, or nearly the same patients. For the last, the positives of
each group were compared with those of the other 1-year tasks: a group is left out if the positives of both tasks are
at least 80% of the positives of either, on most of its datasets. This removed, for example, peritonitis (`k65` of
`delphi_1y`), viral pneumonia (`j12`, which includes COVID-19 pneumonia coded as J12.82) and mood disorder (depressive
disorder).

Of the 59 rows, 40 are tasks: at least two datasets have 10 or more positives and 10 or more negatives in every split.
The others stay in the table with the status `ONE_DATASET`, `TOO_FEW` or `NO_DATA`, explained in
[`delphi_1y`](../delphi_1y). There is no `VAGUE` row, because unspecific groups were left out before counting.

Claude made these choices from the names and code lists. No clinician reviewed them.

Some tasks overlap by design. A group can contain a disease that has its own task, for example `skin_infection` and
cellulitis (`l03`), and two groups can share codes, for example `macrocytic_anemia` and `vitamin_deficiency`. Do not
count such tasks as independent results.

## Dataset notes

The same nine datasets were checked as for [`delphi_1y`](../delphi_1y), and INSPIRE and HCB-WDD are not listed for the
reasons given there. Its notes on the time of diagnoses, `died_by_discharge` and `index_discharge` apply here
unchanged.
