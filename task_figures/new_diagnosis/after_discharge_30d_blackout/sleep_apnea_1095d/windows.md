| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no sleep_apnea_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no sleep_apnea |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: sleep_apnea |
