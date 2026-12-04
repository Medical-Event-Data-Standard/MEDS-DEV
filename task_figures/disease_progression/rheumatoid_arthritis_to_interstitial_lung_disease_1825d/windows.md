| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| first | record start | trigger (exclusive) | no rheumatoid_arthritis |  |
| input | record start | trigger (inclusive) | no interstitial_lung_disease; no death | prediction time at its end |
| blackout | trigger (exclusive) | trigger + 30d (inclusive) | no interstitial_lung_disease |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: interstitial_lung_disease |
