| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no osteoporosis_m81 |  |
| input | record start | trigger (inclusive) | no bone_fracture; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no bone_fracture |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: bone_fracture |
