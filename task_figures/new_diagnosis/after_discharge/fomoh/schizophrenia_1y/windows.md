| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| at_risk | previous fomoh_schizophrenia_at_risk (inclusive) | trigger - 1s (inclusive) |  |  |
| history | record start | previous fomoh_schizophrenia_at_risk - 1095d (inclusive) | at least 1 of any event |  |
| recent_activity | trigger - 730d (inclusive) | trigger (exclusive) | at least 1 of any event |  |
| input | record start | trigger (inclusive) | no fomoh_schizophrenia_case_history; no death | prediction time at its end |
| follow_up | trigger (exclusive) | record end | at least 1 of any event |  |
| target | trigger (exclusive) | trigger + 365d (inclusive) |  | label: fomoh_schizophrenia_case |
