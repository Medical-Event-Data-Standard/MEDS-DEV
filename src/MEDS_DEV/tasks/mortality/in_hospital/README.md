# In-Hospital Mortality Prediction

These tasks predict whether a patient dies before the end of the current hospital stay, from data up to a fixed point
of the stay. The files differ in where the clock starts (hospital or ICU admission, or the end of the first surgery of
the stay) and in how long the input window is. In-ICU mortality is a different set of tasks (`mortality/in_icu`).

These tasks need deaths with a time. For datasets whose deaths have a date only, placed at 23:59:59 after a discharge
on the same day, `mortality/in_hospital_or_24h_after_discharge` has the same tasks, counting deaths up to 24 hours
after the discharge.
