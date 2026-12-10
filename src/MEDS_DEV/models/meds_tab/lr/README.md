# MEDS-Tab Logistic Regression Model

This model fits a logistic regression on the features of [`meds_tab/large`](../large/), using the MEDS-Tab
library (`meds-tab==0.7.1`):

- `meds-tab-tabularize` with MEDS-Tab's defaults: every code seen at least 10 times in the training split, the
    default time windows (2 hours, 12 hours, 1 day, 7 days, 30 days, and the full history) and aggregations
    (`static/present`, `code/count`, `code/recency`, `value/sum`, `value/min`, `value/max`);
- `meds-tab-model model_launcher=logistic_regression`, which fits a single scikit-learn model without a
    hyperparameter sweep: here a pipeline (`meds_tab_lr_pipeline.py`) of a `MaxAbsScaler` and a
    `LogisticRegression` (l2 penalty, `C=1`, `lbfgs`, `max_iter=5000`).

Compared with MEDS-Tab's `logistic_regression` launcher:

- The features are scaled. `MaxAbsScaler` divides each column by its largest absolute value in the training
    split, so presence flags, counts, recency and value sums share one scale, the l2 penalty weighs them alike, and
    the matrix stays sparse. The scaler is pickled with the model and applied unchanged to the scored split.
    MEDS-Tab's own `normalization` option is not used: in meds-tab 0.7.1 each split fits its own scaler.
- `max_iter` is 5000 instead of 100. `predict.py` writes a `manifest.yaml` next to the predictions with the
    solver's status (`converged` or `max_iter`) and iteration count, which the version 2 result format (#485)
    reports in its `training` section.
- scikit-learn is pinned below 1.10 (`requirements.txt`): meds-tab does not pin it, and 1.10 removed the
    `penalty` argument that MEDS-Tab's launcher passes.
- The fit is held to one BLAS thread.

MEDS-Tab stores the predictions of its tree models only, so `predict.py` scores the requested split with the
fitted model.

## Known limitations

- Max-abs scaling uses each column's largest training value, so a single extreme value compresses the rest of
    its column.
- Nothing is tuned: the regularization strength is MEDS-Tab's default, not selected on the tuning split.
