| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no venous_thromboembolism_i26_i81_i82_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no venous_thromboembolism_i26_i81_i82 |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: venous_thromboembolism_i26_i81_i82 |
