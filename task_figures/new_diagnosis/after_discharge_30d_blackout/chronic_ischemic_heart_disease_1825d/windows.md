| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no coronary_artery_disease_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no coronary_artery_disease |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: coronary_artery_disease |
