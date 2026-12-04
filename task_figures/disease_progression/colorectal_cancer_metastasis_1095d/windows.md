| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no colorectal_cancer |  |
| input | record start | trigger (inclusive) | no secondary_malignant_neoplasm; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no secondary_malignant_neoplasm |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: secondary_malignant_neoplasm |
