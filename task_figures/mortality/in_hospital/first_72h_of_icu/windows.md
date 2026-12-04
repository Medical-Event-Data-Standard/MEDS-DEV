| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 3d (inclusive) |  | prediction time at its end |
| in_stay | trigger (exclusive) | trigger + 3d (inclusive) | no hospital_discharge; no death |  |
| target | trigger + 3d (exclusive) | next discharge_or_death (inclusive) |  | label: death |
