| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no iron_deficiency_anemia_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no iron_deficiency_anemia |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: iron_deficiency_anemia |
