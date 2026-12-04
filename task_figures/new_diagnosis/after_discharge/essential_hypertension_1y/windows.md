| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no essential_hypertension_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 1d (inclusive) | no essential_hypertension |  |
| target | trigger + 1d (exclusive) | trigger + 365d (inclusive) |  | label: essential_hypertension |
