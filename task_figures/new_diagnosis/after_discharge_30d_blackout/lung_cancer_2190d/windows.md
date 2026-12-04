| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no lung_cancer_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no lung_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 2190d (inclusive) |  | label: lung_cancer |
