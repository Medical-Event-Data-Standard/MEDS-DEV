| Predicate | Matches | Role |
| --- | --- | --- |
| hospital_admission | ??? |  |
| hospital_discharge | ??? |  |
| surgery | ??? |  |
| surgery_start | ??? |  |
| surgery_end | ??? | trigger |
| map | code ??? |  |
| abnormally_low_map | code ??? with value < 65 | label |
| death | codes matching MEDS_DEATH.* |  |
| discharge_or_death | hospital_discharge or death |  |
