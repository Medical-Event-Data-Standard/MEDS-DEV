| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no retinal_detachment_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no retinal_detachment |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: retinal_detachment |
