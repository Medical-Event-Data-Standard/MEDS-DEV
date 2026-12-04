| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no non_proliferative_diabetic_retinopathy |  |
| input | record start | trigger (inclusive) | no proliferative_diabetic_retinopathy; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no proliferative_diabetic_retinopathy |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: proliferative_diabetic_retinopathy |
