| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no immune_thrombocytopenia_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no immune_thrombocytopenia |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: immune_thrombocytopenia |
