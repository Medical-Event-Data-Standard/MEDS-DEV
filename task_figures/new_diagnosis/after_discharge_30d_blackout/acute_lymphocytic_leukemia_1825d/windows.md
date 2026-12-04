| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no acute_lymphocytic_leukemia_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no acute_lymphocytic_leukemia |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: acute_lymphocytic_leukemia |
