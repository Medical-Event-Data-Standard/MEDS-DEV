| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no atrial_fibrillation_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no atrial_fibrillation |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: atrial_fibrillation |
