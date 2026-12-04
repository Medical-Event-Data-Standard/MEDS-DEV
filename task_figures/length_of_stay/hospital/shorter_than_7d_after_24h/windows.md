| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 1d (inclusive) |  | prediction time at its end |
| in_stay | trigger (exclusive) | trigger + 1d (inclusive) | no hospital_discharge; no death |  |
| target | trigger + 1d (exclusive) | trigger + 7d (inclusive) |  | label: hospital_discharge |
