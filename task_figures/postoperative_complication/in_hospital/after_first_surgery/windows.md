| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) |  | prediction time at its end |
| this_surgery | previous surgery_start (inclusive) | trigger (inclusive) | no hospital_discharge; no death |  |
| stay_before_surgery | previous hospital_admission (inclusive) | previous surgery_start (exclusive) | no surgery; no hospital_discharge; no death |  |
| target | trigger (exclusive) | next hospital_discharge (inclusive) |  | label: postoperative_complication |
