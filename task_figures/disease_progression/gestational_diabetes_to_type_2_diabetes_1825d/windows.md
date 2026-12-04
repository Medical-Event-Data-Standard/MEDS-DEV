| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no gestational_diabetes |  |
| input | record start | trigger (inclusive) | no type_2_diabetes; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no type_2_diabetes |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: type_2_diabetes |
