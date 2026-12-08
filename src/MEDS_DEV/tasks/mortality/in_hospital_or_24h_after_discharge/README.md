# In-Hospital Mortality, Counting Deaths up to 24 Hours After Discharge

These tasks are the `mortality/in_hospital` tasks of the same file names (`first_24h`, `first_48h` and
`first_{12h,24h,48h,72h}_of_icu`), except that a death in the 24 hours after the hospital discharge also counts as
positive. The cohort, the prediction time and the input window are unchanged.

They are for datasets whose deaths have a date but no time, such as `INSPECT-OMOP`. Those conversions place a death at
23:59:59, so a death on the day of discharge comes after the discharge, and `mortality/in_hospital` labels it a
survival. Such datasets are therefore not listed on `mortality/in_hospital`. With the 24 hours, a death on the
discharge day counts, and a death on the next day never does: at 23:59:59 the next day, it is at least 24 hours after
any discharge on the day before, and the window excludes its 24th hour.

The rule also counts a patient who was discharged alive and died later the same day. Deaths cluster on the discharge
date, so most of these deaths are in-hospital deaths: in `INSPECT-OMOP`, 67% of the deaths within 32 days after a
discharge are on the discharge date. On a dataset with death times, the tasks would count every death in the 24 hours
after a live discharge, so only datasets with date-only deaths list them. Compare their results with
`mortality/in_hospital` only with this in mind.

The label window runs from the end of the stay (the first discharge or death after the input window) to 24 hours
later, start included and end excluded. A death that ends the stay is at its start, so in-hospital deaths are still
positive.
