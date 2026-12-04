| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no myelodysplastic_syndrome |  |
| input | record start | trigger (inclusive) | no all_leukemia; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no all_leukemia |  |
| target | trigger + 30d (exclusive) | trigger + 730d (inclusive) |  | label: all_leukemia |
