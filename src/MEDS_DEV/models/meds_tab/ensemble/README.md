# MEDS-Tab Ensemble Model

This model trains MEDS-Tab's bagged `medsboost` ensemble on the features of [`meds_tab/large`](../large/),
using the MEDS-Tab library (`meds-tab==0.7.4`):

- `meds-tab-tabularize` with MEDS-Tab's defaults: every code seen at least 10 times in the training split, the
    default time windows (2 hours, 12 hours, 1 day, 7 days, 30 days, and the full history) and aggregations
    (`static/present`, `code/count`, `code/recency`, `value/sum`, `value/min`, `value/max`);
- `meds-tab-model model_launcher=medsboost_mix6`, without a hyperparameter sweep.

`medsboost_mix6` trains 6 `medsboost` models on the train and tuning splits and averages their predicted
probabilities:

- members 1, 3 and 5 are strongly regularized (15 leaves, at least 300 rows per leaf, `lambda_l2` 10, up to
    3,000 trees, and a learning rate set from the number of training positives);
- members 2, 4 and 6 use the `medsboost` defaults, which depend on the training prevalence;
- each member early-stops on its own 11% of the subjects (stratified by outcome) rather than on the tuning
    split.

On held-out data of 13 MIMIC-IV tasks, MEDS-Tab reports that it beat the single default `medsboost` model of
[`meds_tab/large`](../large/) on every task (+0.001 to +0.032 AUROC), with the largest gains on rare outcomes.
See the [usage guide](https://meds-tab.readthedocs.io/en/latest/usage_guide/) for the evidence.

## Known limitations

- Training costs about 6 times that of `meds_tab/large`.
- The members train on the tuning split, so the tuning AUROC that `meds-tab-model` logs is in-sample. The
    held-out predictions used by MEDS-DEV are not affected.
