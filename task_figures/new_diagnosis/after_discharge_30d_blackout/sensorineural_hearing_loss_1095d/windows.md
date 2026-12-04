| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no sensorineural_hearing_loss_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no sensorineural_hearing_loss |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: sensorineural_hearing_loss |
