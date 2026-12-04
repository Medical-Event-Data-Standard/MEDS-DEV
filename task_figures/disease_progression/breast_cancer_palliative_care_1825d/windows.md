| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no breast_cancer |  |
| input | record start | trigger (inclusive) | no palliative_care_encounter; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no palliative_care_encounter |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: palliative_care_encounter |
