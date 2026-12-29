# New Procedure

This folder contains tasks for predicting that a procedure will be recorded for a patient in a window after the
prediction time; in most tasks for the first time, as each task's description says. Procedures are groups of procedure
codes (ICD-10-PCS, ICD-9-CM procedure codes, CPT4, HCPCS, SNOMED), defined per dataset by the task's predicates. Where
a dataset's procedure codes are billing codes, they are timed at the discharge of the stay that carries them, so the
procedure is seen when that stay ends.
