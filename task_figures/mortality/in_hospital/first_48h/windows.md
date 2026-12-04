| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 2d (inclusive) |  | prediction time at its end |
| in_stay | trigger (exclusive) | trigger + 2d (inclusive) | no hospital_discharge; no death |  |
| target | trigger + 2d (exclusive) | next discharge_or_death (inclusive) |  | label: death |
