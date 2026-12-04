| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no icu_discharge | prediction time at its end |
| gap | trigger (exclusive) | trigger + 2h (inclusive) | no icu_discharge; no death |  |
| target | trigger + 2h (exclusive) | trigger + 1d (inclusive) |  | label: icu_discharge |
