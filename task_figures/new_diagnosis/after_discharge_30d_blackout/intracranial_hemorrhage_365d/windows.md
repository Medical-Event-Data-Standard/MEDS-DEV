| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no intracranial_hemorrhage_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no intracranial_hemorrhage |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: intracranial_hemorrhage |
