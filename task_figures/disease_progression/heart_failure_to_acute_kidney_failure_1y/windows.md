| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no heart_failure |  |
| input | record start | trigger (inclusive) | no acute_kidney_failure; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no acute_kidney_failure |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: acute_kidney_failure |
