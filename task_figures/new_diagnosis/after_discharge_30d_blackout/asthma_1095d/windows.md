| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no asthma_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no asthma |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: asthma |
