| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no colorectal_cancer |  |
| input | record start | trigger (inclusive) | no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no death |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: death |
