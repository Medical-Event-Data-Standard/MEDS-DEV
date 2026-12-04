| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 1d (inclusive) |  | prediction time at its end |
| in_stay | trigger (inclusive) | trigger + 1d (inclusive) | no hospital_discharge; no death; no abnormally_high_creatinine |  |
| target | trigger + 1d (exclusive) | next discharge_or_death (inclusive) |  | label: abnormally_high_creatinine |
