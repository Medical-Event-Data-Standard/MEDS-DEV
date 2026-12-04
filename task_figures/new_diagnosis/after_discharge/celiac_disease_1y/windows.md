| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no celiac_disease; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 1d (inclusive) | no celiac_disease |  |
| target | trigger + 1d (exclusive) | trigger + 365d (inclusive) |  | label: celiac_disease |
