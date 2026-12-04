| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no type_2_diabetes |  |
| input | record start | trigger (inclusive) | no diabetic_nephropathy; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no diabetic_nephropathy |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: diabetic_nephropathy |
