| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | at least 1 of any event; no death | prediction time at its end |
| no_prior | record start | trigger + 90d (inclusive) | no end_stage_renal_disease_history |  |
| target | trigger + 90d (exclusive) | trigger + 455d (inclusive) |  | label: end_stage_renal_disease |
| followup | trigger + 455d (exclusive) | record end | at least 1 of any event |  |
