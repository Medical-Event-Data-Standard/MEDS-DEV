| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no non_alcoholic_fatty_liver_disease |  |
| input | record start | trigger (inclusive) | no liver_fibrosis; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no liver_fibrosis |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: liver_fibrosis |
