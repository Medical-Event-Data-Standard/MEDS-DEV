| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no chronic_obstructive_pulmonary_disease |  |
| input | record start | trigger (inclusive) | no chronic_respiratory_failure; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no chronic_respiratory_failure |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: chronic_respiratory_failure |
