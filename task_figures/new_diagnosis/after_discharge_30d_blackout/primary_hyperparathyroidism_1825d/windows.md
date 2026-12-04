| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no primary_hyperparathyroidism_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no primary_hyperparathyroidism |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: primary_hyperparathyroidism |
