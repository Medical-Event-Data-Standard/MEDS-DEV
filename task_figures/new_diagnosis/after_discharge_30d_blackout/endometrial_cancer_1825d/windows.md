| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no endometrial_cancer_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no endometrial_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: endometrial_cancer |
