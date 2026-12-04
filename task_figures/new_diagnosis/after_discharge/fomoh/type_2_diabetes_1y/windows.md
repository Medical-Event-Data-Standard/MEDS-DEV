| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| history | record start | trigger - 730d (inclusive) | at least 1 of any event |  |
| age | record start | trigger - 12784d (inclusive) | at least 1 birth |  |
| recent_activity | trigger - 730d (inclusive) | trigger (exclusive) | at least 1 of any event |  |
| input | record start | trigger (inclusive) | no fomoh_type_2_diabetes_case_history; no death | prediction time at its end |
| follow_up | trigger (exclusive) | record end | at least 1 of any event |  |
| target | trigger (exclusive) | trigger + 365d (inclusive) |  | label: fomoh_type_2_diabetes_case |
