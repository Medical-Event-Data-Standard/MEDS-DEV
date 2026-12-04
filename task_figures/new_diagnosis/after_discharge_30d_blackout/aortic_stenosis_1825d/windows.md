| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no aortic_stenosis_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no aortic_stenosis |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: aortic_stenosis |
