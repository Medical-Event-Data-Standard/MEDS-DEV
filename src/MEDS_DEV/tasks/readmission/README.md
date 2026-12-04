# Readmission Prediction

This folder contains tasks for predicting a return to hospital or to the ICU after a discharge. The prediction is
made at the discharge, except in `after_ctpa`, which predicts an inpatient (`Visit/IP`) admission after a CT pulmonary
angiogram. None of these tasks separates planned from unplanned readmissions, and a record that ends before the
target window is over is labelled negative.
