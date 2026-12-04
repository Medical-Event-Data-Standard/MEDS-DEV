| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no chronic_kidney_disease_stage_2 |  |
| input | record start | trigger (inclusive) | no chronic_kidney_disease_stage_3; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no chronic_kidney_disease_stage_3 |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: chronic_kidney_disease_stage_3 |
