| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no covid_19 |  |
| input | record start | trigger (inclusive) | no long_covid; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no long_covid |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: long_covid |
