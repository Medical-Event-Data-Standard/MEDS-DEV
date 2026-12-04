| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 12h (inclusive) |  | prediction time at its end |
| in_stay | trigger (exclusive) | trigger + 12h (inclusive) | no hospital_discharge; no death |  |
| gap | trigger + 12h (exclusive) | trigger + 1d (inclusive) | no hospital_discharge; no death; no icu_admission |  |
| target | trigger + 1d (exclusive) | next discharge_or_death (inclusive) |  | label: icu_admission |
