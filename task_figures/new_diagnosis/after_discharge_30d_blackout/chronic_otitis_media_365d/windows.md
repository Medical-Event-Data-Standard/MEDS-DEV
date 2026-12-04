| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no chronic_otitis_media_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no chronic_otitis_media |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: chronic_otitis_media |
