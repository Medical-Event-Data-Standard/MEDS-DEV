| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 12h (inclusive) |  | prediction time at its end |
| in_stay | trigger (exclusive) | trigger + 12h (inclusive) | no hospital_discharge; no death |  |
| target | trigger + 12h (exclusive) | next discharge_or_death (inclusive) |  | label: death |
