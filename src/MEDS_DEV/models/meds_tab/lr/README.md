# MEDS-Tab Logistic Regression Model

This model fits a logistic regression on the features of [`meds_tab/large`](../large/), using the MEDS-Tab
library (`meds-tab==0.7.5`):

- `meds-tab-tabularize` with MEDS-Tab's defaults: every code seen at least 10 times in the training split, the
    default time windows (2 hours, 12 hours, 1 day, 7 days, 30 days, and the full history) and aggregations
    (`static/present`, `code/count`, `code/recency`, `value/sum`, `value/min`, `value/max`);
- `meds-tab-model model_launcher=logistic_regression`, which fits a single scikit-learn `LogisticRegression`
    (l2 penalty, `C=1`, `lbfgs`, `max_iter=5000`) without a hyperparameter sweep, on features scaled by MEDS-Tab's
    max-abs scaler.

Compared with MEDS-Tab's `logistic_regression` launcher:

- The features are scaled (`max_abs_scaler`). The scaler divides each column by its largest absolute value in
    the training split, so presence flags, counts, recency and value sums share one scale, the l2 penalty weighs
    them alike, and the matrix stays sparse. MEDS-Tab fits it on the training split and applies it unchanged to
    the tuning and held-out splits (meds-tab 0.7.5 and later).
- `max_iter` is 5000 instead of 100. MEDS-Tab writes the solver's iterations next to the model
    (`training_info.json`), and `training_manifest.py` turns them into a `manifest.yaml` with the solver's status
    (`converged` or `max_iter`) and iteration count, which the version 2 result format (#485) reports in its
    `training` section.
- The fit is held to one BLAS thread.

MEDS-Tab writes the predictions of every split next to the fitted model; `predict_supervised` copies the requested
one.

## Known limitations

- Max-abs scaling uses each column's largest training value, so a single extreme value compresses the rest of
    its column.
- Nothing is tuned: the regularization strength is MEDS-Tab's default, not selected on the tuning split.
