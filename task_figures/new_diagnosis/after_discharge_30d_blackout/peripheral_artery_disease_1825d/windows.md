| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no peripheral_artery_disease_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no peripheral_artery_disease |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: peripheral_artery_disease |
