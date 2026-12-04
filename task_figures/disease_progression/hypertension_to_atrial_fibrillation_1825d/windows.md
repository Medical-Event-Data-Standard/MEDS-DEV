| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no essential_hypertension |  |
| input | record start | trigger (inclusive) | no atrial_fibrillation; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no atrial_fibrillation |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: atrial_fibrillation |
