| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 1d (inclusive) |  | prediction time at its end |
| in_stay | trigger (exclusive) | trigger + 1d (inclusive) | no icu_discharge; no death |  |
| target | trigger + 1d (exclusive) | trigger + 3d (inclusive) |  | label: icu_discharge |
