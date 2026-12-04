| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no mild_cognitive_impairment |  |
| input | record start | trigger (inclusive) | no alzheimer_disease; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no alzheimer_disease |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: alzheimer_disease |
