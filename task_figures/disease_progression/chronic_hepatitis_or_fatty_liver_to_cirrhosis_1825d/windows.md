| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no chronic_hepatitis_or_fatty_liver |  |
| input | record start | trigger (inclusive) | no cirrhosis; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no cirrhosis |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: cirrhosis |
