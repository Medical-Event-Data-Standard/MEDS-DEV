| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no aortic_aneurysm_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no aortic_aneurysm |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: aortic_aneurysm |
