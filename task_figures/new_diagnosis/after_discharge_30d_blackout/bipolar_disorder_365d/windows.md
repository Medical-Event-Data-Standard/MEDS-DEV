| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no bipolar_disorder_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no bipolar_disorder |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: bipolar_disorder |
