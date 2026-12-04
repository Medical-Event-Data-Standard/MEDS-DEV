| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no acute_pancreatitis_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no acute_pancreatitis |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: acute_pancreatitis |
