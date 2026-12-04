| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no coronary_artery_disease |  |
| input | record start | trigger (inclusive) | no acute_myocardial_infarction_i21; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no acute_myocardial_infarction_i21 |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: acute_myocardial_infarction_i21 |
