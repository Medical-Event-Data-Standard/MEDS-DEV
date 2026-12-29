# Deterioration

Composite outcomes that stand for a patient getting worse in hospital: death, transfer to the ICU, cardiac arrest or
ventilation. Each task file names the events it combines.

INSPECT-OMOP records a death and most procedures only with their date, so some of the outcomes of
`death_or_ventilation_within_48h` there may lie before the prediction on the same day.
