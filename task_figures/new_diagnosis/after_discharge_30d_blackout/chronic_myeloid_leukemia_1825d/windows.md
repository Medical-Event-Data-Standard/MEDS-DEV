| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no chronic_myeloid_leukemia_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no chronic_myeloid_leukemia |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: chronic_myeloid_leukemia |
