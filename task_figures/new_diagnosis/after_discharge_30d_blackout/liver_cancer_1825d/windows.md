| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no liver_cancer_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no liver_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: liver_cancer |
