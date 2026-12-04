| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no colorectal_cancer_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no colorectal_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: colorectal_cancer |
