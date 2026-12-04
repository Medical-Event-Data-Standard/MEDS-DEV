| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger + 1d (inclusive) |  | prediction time at its end |
| in_stay | trigger (inclusive) | trigger + 1d (inclusive) | no hospital_discharge; no death; no icu_admission |  |
| target | trigger + 1d (exclusive) | trigger + 2d (inclusive) |  | label: icu_admission |
