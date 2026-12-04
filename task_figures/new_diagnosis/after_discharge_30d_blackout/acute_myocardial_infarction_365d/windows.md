| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no acute_myocardial_infarction_i21_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no acute_myocardial_infarction_i21 |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: acute_myocardial_infarction_i21 |
