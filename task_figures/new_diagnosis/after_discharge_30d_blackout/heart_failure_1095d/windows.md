| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no heart_failure_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no heart_failure |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: heart_failure |
