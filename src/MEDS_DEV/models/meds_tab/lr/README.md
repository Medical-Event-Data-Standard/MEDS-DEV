# MEDS-Tab Logistic Regression Model

This model fits a logistic regression on the features of [`meds_tab/large`](../large/), using the MEDS-Tab
library (`meds-tab==0.7.4`):

- `meds-tab-tabularize` with MEDS-Tab's defaults: every code seen at least 10 times in the training split, the
    default time windows (2 hours, 12 hours, 1 day, 7 days, 30 days, and the full history) and aggregations
    (`static/present`, `code/count`, `code/recency`, `value/sum`, `value/min`, `value/max`);
- `meds-tab-model model_launcher=logistic_regression`, which fits a single scikit-learn `LogisticRegression`
    (l2 penalty, `C=1`, `lbfgs`), without a hyperparameter sweep.

Compared with MEDS-Tab's `logistic_regression` launcher, one setting is changed: `max_iter` is 1000 instead of
100\. MEDS-Tab does not scale the features, so the solver works on raw counts and sums and usually stops at
100 iterations before it has converged. The fit is also held to one BLAS thread.

MEDS-Tab stores the predictions of its tree models only, so `predict.py` scores the requested split with the
fitted model.

## Resources

These configurations completed on the MEDS-DEV study cluster, under SLURM, with one job per task in an Apptainer
sandbox using node-local scratch. Each row gives the CPUs and GPUs requested and the memory request most
tasks ran with, plus the largest request any completed task used when it differs. Memory is a request, not a
measured peak: SLURM's reported peak (MaxRSS) is not given, as memory-mapped data can make it exceed the
request of a job that completed. The suggested `--time` is 1.5 times the longest run, rounded up. The GPU model
was not recorded.

| Dataset      | Per-task job                                                                                     | Tasks completed |
| ------------ | ------------------------------------------------------------------------------------------------ | --------------- |
| ALOTT        | CPU only, 8 CPUs, 64 GB (largest used: 192 GB); `--time 4 h` (typical 1 min, longest 84 min)     | 28              |
| CDSL         | CPU only, 8 CPUs, 64 GB (largest used: 192 GB); `--time 30 min` (typical \<1 min, longest 1 min) | 23              |
| EHRShot-OMOP | CPU only, 8 CPUs, 64 GB (largest used: 96 GB); `--time 30 min` (typical 4 min, longest 15 min)   | 24              |
| eICU         | CPU only, 8 CPUs, 64 GB; `--time 30 min` (typical 5 min, longest 12 min)                         | 35              |
| HIRID        | CPU only, 8 CPUs, 64 GB (largest used: 192 GB); `--time 8 h` (typical 1 min, longest 2.9 h)      | 34              |
| INSPIRE      | CPU only, 8 CPUs, 64 GB (largest used: 192 GB); `--time 2 h` (typical 1 min, longest 42 min)     | 83              |
| MC-MED       | CPU only, 8 CPUs, 64 GB; `--time 30 min` (typical \<1 min, longest 2 min)                        | 23              |
| MIMIC-IV     | CPU only, 8 CPUs, 64 GB; `--time 2 h` (typical 6 min, longest 50 min)                            | 165             |
| MOVER        | CPU only, 4 CPUs, 96 GB; `--time 2 h` (typical 2 min, longest 52 min)                            | 50              |
| NWICU        | CPU only, 8 CPUs, 64 GB (largest used: 256 GB); `--time 4 h` (typical 1 min, longest 2.1 h)      | 87              |
| PICdb        | CPU only, 8 CPUs, 64 GB; `--time 30 min` (typical \<1 min, longest \<1 min)                      | 26              |
| Zigong       | CPU only, 8 CPUs, 64 GB (largest used: 192 GB); `--time 30 min` (typical \<1 min, longest 6 min) | 34              |

## Known limitations

- The features are not scaled. A logistic regression is sensitive to the scale of its columns (unlike the
    trees of `meds_tab/large`), so very large numeric values can dominate the fit.
- Nothing is tuned: the regularization strength is MEDS-Tab's default, not selected on the tuning split.
