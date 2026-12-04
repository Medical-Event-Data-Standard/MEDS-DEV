| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no prostate_cancer_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no prostate_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: prostate_cancer |
