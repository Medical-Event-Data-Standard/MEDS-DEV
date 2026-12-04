| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no interstitial_lung_disease_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no interstitial_lung_disease |  |
| target | trigger + 30d (exclusive) | trigger + 1825d (inclusive) |  | label: interstitial_lung_disease |
