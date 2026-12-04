| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no chronic_lymphocytic_leukemia |  |
| input | record start | trigger (inclusive) | no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no death |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: death |
