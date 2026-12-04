| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no chronic_obstructive_pulmonary_disease |  |
| input | record start | trigger (inclusive) | no pulmonary_hypertension; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no pulmonary_hypertension |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: pulmonary_hypertension |
