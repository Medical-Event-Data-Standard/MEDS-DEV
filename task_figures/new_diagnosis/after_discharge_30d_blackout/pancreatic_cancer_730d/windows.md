| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no pancreatic_cancer_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no pancreatic_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 730d (inclusive) |  | label: pancreatic_cancer |
