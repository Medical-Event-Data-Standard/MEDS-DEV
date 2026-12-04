| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no chronic_kidney_disease_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no chronic_kidney_disease |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: chronic_kidney_disease |
