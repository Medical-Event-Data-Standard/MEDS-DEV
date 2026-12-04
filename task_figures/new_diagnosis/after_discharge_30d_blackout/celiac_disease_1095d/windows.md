| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no celiac_disease_k900; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no celiac_disease_k900 |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: celiac_disease_k900 |
