| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no pancreatic_cancer; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 1d (inclusive) | no pancreatic_cancer |  |
| target | trigger + 1d (exclusive) | trigger + 365d (inclusive) |  | label: pancreatic_cancer |
