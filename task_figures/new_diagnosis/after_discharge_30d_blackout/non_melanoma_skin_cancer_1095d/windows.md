| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no non_melanoma_skin_cancer_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no non_melanoma_skin_cancer |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: non_melanoma_skin_cancer |
