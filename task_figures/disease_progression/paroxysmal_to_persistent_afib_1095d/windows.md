| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no paroxysmal_atrial_fibrillation |  |
| input | record start | trigger (inclusive) | no persistent_atrial_fibrillation; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no persistent_atrial_fibrillation |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: persistent_atrial_fibrillation |
