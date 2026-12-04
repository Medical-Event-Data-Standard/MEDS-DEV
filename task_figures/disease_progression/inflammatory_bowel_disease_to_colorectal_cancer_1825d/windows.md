| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no inflammatory_bowel_disease |  |
| input | record start | trigger (inclusive) | no colorectal_cancer; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no colorectal_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: colorectal_cancer |
