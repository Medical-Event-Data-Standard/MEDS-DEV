| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no crohn_disease_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no crohn_disease |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: crohn_disease |
