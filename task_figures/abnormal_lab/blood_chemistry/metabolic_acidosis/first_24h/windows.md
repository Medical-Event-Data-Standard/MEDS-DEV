| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 1d (inclusive) | no abnormally_low_bicarbonate | prediction time at its end |
| no_discharge | trigger (exclusive) | trigger + 2d (inclusive) | no hospital_admission; no discharge_or_death |  |
| no_children | trigger - 6570d (inclusive) | trigger (inclusive) | no birth |  |
| target | trigger + 1d (exclusive) | trigger + 2d (inclusive) | at least 1 bicarbonate | label: abnormally_low_bicarbonate |
