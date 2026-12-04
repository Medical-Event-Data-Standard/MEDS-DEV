| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no alzheimer_disease_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no alzheimer_disease |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: alzheimer_disease |
