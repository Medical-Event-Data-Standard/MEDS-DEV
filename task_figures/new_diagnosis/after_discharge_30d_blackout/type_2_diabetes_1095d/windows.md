| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no type_2_diabetes_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no type_2_diabetes |  |
| target | trigger + 30d (exclusive) | trigger + 1095d (inclusive) |  | label: type_2_diabetes |
