| Window | From | To | Requires | Role |
| --- | --- | --- | --- | --- |
| input | record start | trigger (inclusive) | no nephrotic_syndrome_history; no death | prediction time at its end |
| gap | trigger (exclusive) | trigger + 30d (inclusive) | no nephrotic_syndrome |  |
| target | trigger + 30d (exclusive) | trigger + 365d (inclusive) |  | label: nephrotic_syndrome |
