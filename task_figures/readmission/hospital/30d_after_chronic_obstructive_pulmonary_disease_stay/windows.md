| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| stay | previous hospital_admission (inclusive) | trigger (inclusive) | at least 1 chronic_obstructive_pulmonary_disease; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 1d (inclusive) | no hospital_admission |  |
| target | trigger + 1d (exclusive) | trigger + 30d (inclusive) |  | label: hospital_admission |
