| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no acute_myocardial_infarction_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 1d (inclusive) | no acute_myocardial_infarction |  |
| target | trigger + 1d (exclusive) | trigger + 365d (inclusive) |  | label: acute_myocardial_infarction |
