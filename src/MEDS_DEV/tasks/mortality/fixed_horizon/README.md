# Mortality Within a Fixed Horizon

These tasks predict death within a fixed number of days of the prediction time: the same task at several horizons,
which is how a time-to-event question is asked with binary labels. The longer windows extend beyond the stay, so
their labels are only meaningful on datasets that record deaths after discharge.

- `*_after_first_24h_of_icu`: the prediction time is 24 hours after an ICU admission.
- `*_after_ctpa`: the prediction time is a CT pulmonary angiogram (CTPA), as in the mortality tasks of the INSPECT
    benchmark (Huang et al., 2023). Deaths in the first day after the CTPA exclude the patient.
