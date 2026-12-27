# New Medication Use

This folder contains tasks for predicting that a medication will be given to a patient in a window after the
prediction time; in most tasks for the first time, as each task's description says. Medications are groups of drug
codes, defined per dataset by the task's predicates. The label counts administrations recorded by the hospital (for
example eMAR or MAR records), not prescriptions or home-medication lists, so use outside the hospital is not seen. On
OMOP builds a drug record does not separate orders from administrations, so there the label is the first drug record
of any kind; each task family's README says how its datasets record drugs.
