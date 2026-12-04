| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no barrett_esophagus |  |
| input | record start | trigger (inclusive) | no esophageal_cancer; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no esophageal_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: esophageal_cancer |
