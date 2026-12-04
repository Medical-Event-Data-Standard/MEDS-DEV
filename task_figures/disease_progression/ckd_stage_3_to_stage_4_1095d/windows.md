| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no chronic_kidney_disease_stage_3 |  |
| input | record start | trigger (inclusive) | no chronic_kidney_disease_stage_4_or_higher; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no chronic_kidney_disease_stage_4_or_higher |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: chronic_kidney_disease_stage_4_or_higher |
