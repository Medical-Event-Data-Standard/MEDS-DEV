| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no pancreatic_cancer |  |
| input | record start | trigger (inclusive) | no secondary_malignant_neoplasm; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no secondary_malignant_neoplasm |  |
| target | trigger + 30d (exclusive) | trigger + 730d (inclusive) |  | label: secondary_malignant_neoplasm |
