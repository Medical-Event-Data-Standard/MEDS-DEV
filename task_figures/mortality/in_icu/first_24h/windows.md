| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 1d (inclusive) |  | prediction time at its end |
| gap | trigger (exclusive) | trigger + 2d (inclusive) | no icu_admission; no discharge_or_death |  |
| target | trigger + 2d (exclusive) | next discharge_or_death (inclusive) |  | label: death |
