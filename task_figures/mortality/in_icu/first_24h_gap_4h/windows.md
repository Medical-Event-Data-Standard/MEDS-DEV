| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 1d (inclusive) |  | prediction time at its end |
| in_stay | trigger (exclusive) | trigger + 1d (inclusive) | no icu_discharge; no death |  |
| gap | trigger + 1d (exclusive) | trigger + 28h (inclusive) | no icu_discharge; no death |  |
| target | trigger + 28h (exclusive) | next discharge_or_death (inclusive) |  | label: death |
