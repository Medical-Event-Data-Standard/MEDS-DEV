| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no essential_hypertension |  |
| input | record start | trigger (inclusive) | no heart_failure; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no heart_failure |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: heart_failure |
