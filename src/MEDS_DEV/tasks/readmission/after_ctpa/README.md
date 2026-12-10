# Inpatient Admission After a CT Pulmonary Angiogram

An inpatient admission within a fixed time of a CT pulmonary angiogram (CTPA), predicted at the CTPA. These are the
readmission tasks of the INSPECT benchmark (Huang et al., 2023), whose prediction times are CTPA studies. Unlike the
other readmission tasks, the prediction is not made at a discharge. Many CTPAs are done during a hospital stay, so
admissions that start in the first day after the CTPA are not counted, which keeps that stay from counting as an
admission.

As in INSPECT, only admissions whose standard visit concept is Inpatient Visit (OMOP `Visit/IP`) count, through the
`visit_ip_admission` predicate. Admissions through the emergency department (`Visit/ERIP`), which `hospital_admission`
includes, do not.
