| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no benign_prostatic_hyperplasia |  |
| input | record start | trigger (inclusive) | no urinary_retention; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no urinary_retention |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: urinary_retention |
