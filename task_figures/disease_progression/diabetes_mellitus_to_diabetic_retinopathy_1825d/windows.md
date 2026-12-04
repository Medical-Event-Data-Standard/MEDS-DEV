| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no diabetes_mellitus |  |
| input | record start | trigger (inclusive) | no diabetic_retinopathy; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no diabetic_retinopathy |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: diabetic_retinopathy |
