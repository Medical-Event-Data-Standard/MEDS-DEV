# OHDSI PhenotypeLibrary Phenotypes: new medication use after discharge

1 hand-reviewed task from [OHDSI PhenotypeLibrary](https://github.com/OHDSI/PhenotypeLibrary) cohorts whose entry is a drug exposure: the first medication administration of the cohort recorded in the dataset more than 1 day and at most 365 days after a hospital discharge, predicted at the discharge. They share the framing, provenance, review and dataset notes of the diagnosis tasks, described in [`new_diagnosis/after_discharge/phenotype_library`](../../../new_diagnosis/after_discharge/phenotype_library/README.md). The code lists were reviewed by LLM reviewers, with no human terminology review.

A positive is an administration recorded by the hospital (eMAR, MAR or ICU administration records), not a prescription: outpatient use is not seen, so this is not a "new user" definition. Orders and home-medication entries may extend the history (the "new" exclusion) on datasets that have them, never the label. MIMIC-III-CareVue has prescriptions only and no task.

On the stay-based and ICU datasets (MOVER, ALOTT, MIMIC-III-CareVue, AUMCdb, SICdb) a positive is in practice an administration recorded at a later admission; on AUMCdb a row is an ICU discharge, and on SICdb the hospital discharge of an ICU case.

| Task                         | Cohort                                                                                                                 | MIMIC-IV | NWICU  | INSPECT-OMOP | MOVER                          | EHRShot-OMOP | MIMIC-III-CareVue | ALOTT  | INSPIRE  | AUMCdb                         | SICdb                          | MC-MED  |
| ---------------------------- | ---------------------------------------------------------------------------------------------------------------------- | -------- | ------ | ------------ | ------------------------------ | ------------ | ----------------- | ------ | -------- | ------------------------------ | ------------------------------ | ------- |
| `fluoroquinolone_new_use_1y` | [1043](https://github.com/OHDSI/PhenotypeLibrary/blob/40106e4e2892d883c208b9df10ad56711da3e21d/inst/cohorts/1043.json) | listed   | listed | listed       | listed (patients undetermined) | listed       | no codes          | listed | no codes | listed (patients undetermined) | listed (patients undetermined) | pending |

Cells as in the family README: `listed`, `listed (patients undetermined)`, `pending`, `below rule`, `no codes`, `excluded`. Pending fixes, builds and evidence: the family README.
