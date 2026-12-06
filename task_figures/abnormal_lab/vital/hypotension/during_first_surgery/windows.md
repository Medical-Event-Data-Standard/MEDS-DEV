| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) |  | prediction time at its end |
| stay_before_surgery | previous hospital_admission (inclusive) | trigger (exclusive) | no surgery; no hospital_discharge; no death |  |
| target | trigger (exclusive) | next surgery_end (inclusive) | at least 1 map; no hospital_discharge; no death | label: abnormally_low_map |
