| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no atrial_fibrillation |  |
| input | record start | trigger (inclusive) | no ischemic_stroke; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no ischemic_stroke |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: ischemic_stroke |
