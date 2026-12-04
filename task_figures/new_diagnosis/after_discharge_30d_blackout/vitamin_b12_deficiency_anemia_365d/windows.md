| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no vitamin_b12_deficiency_anemia; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no vitamin_b12_deficiency_anemia |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: vitamin_b12_deficiency_anemia |
