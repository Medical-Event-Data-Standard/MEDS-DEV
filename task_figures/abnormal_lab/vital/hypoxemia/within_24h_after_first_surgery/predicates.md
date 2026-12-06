| Predicate | Matches | Role |
| --- | --- | --- |
| hospital_admission | ??? |  |
| hospital_discharge | ??? |  |
| surgery | ??? |  |
| surgery_start | ??? |  |
| surgery_end | ??? | trigger |
| spo2 | code ??? |  |
| abnormally_low_spo2 | code ??? with value < 90 | label |
| death | codes matching MEDS_DEATH.* |  |
| discharge_or_death | hospital_discharge or death |  |
