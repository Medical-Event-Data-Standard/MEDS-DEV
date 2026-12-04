| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no rheumatoid_arthritis_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no rheumatoid_arthritis |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: rheumatoid_arthritis |
