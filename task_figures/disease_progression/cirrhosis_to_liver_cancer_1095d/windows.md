| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no cirrhosis |  |
| input | record start | trigger (inclusive) | no liver_cancer; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no liver_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: liver_cancer |
