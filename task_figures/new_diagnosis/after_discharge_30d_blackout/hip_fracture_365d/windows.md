| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no hip_fracture_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no hip_fracture |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: hip_fracture |
