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

## Resources

These configurations completed on the MEDS-DEV study cluster, under SLURM, with one job per task in an Apptainer
sandbox using node-local scratch. Each row gives the CPUs and GPUs requested and the memory request most
tasks ran with, plus the largest request any completed task used when it differs. Memory is a request, not a
measured peak: SLURM's reported peak (MaxRSS) is not given, as memory-mapped data can make it exceed the
request of a job that completed. The suggested `--time` is 1.5 times the longest run, rounded up. The GPU model
was not recorded.

| Dataset      | Per-task job                                                                                     | Tasks completed |
| ------------ | ------------------------------------------------------------------------------------------------ | --------------- |
| ALOTT        | CPU only, 8 CPUs, 96 GB; `--time 30 min` (typical 1 min, longest 12 min)                         | 31              |
| CDSL         | CPU only, 8 CPUs, 96 GB; `--time 30 min` (typical \<1 min, longest 4 min)                        | 23              |
| EHRShot-OMOP | CPU only, 8 CPUs, 96 GB; `--time 30 min` (typical 4 min, longest 14 min)                         | 24              |
| eICU         | CPU only, 8 CPUs, 96 GB (largest used: 256 GB); `--time 24 h` (typical 5 min, longest 11.0 h)    | 40              |
| HIRID        | CPU only, 8 CPUs, 96 GB; `--time 30 min` (typical 1 min, longest 19 min)                         | 34              |
| INSPIRE      | CPU only, 8 CPUs, 96 GB; `--time 30 min` (typical 1 min, longest 16 min)                         | 85              |
| MC-MED       | CPU only, 8 CPUs, 96 GB; `--time 30 min` (typical \<1 min, longest 5 min)                        | 25              |
| MIMIC-IV     | CPU only, 8 CPUs, 96 GB (largest used: 256 GB); `--time 4 h` (typical 8 min, longest 2.4 h)      | 169             |
| MOVER        | CPU only, 8 CPUs, 64 GB; `--time 1 h` (typical 2 min, longest 20 min)                            | 50              |
| NWICU        | CPU only, 8 CPUs, 96 GB (largest used: 256 GB); `--time 1 h` (typical 1 min, longest 30 min)     | 90              |
| PICdb        | CPU only, 8 CPUs, 96 GB (largest used: 256 GB); `--time 1 h` (typical \<1 min, longest 31 min)   | 28              |
| Zigong       | CPU only, 8 CPUs, 96 GB (largest used: 256 GB); `--time 30 min` (typical \<1 min, longest 5 min) | 34              |

## Known limitations

- Training costs about 6 times that of `meds_tab/large`.
- The members train on the tuning split, so the tuning AUROC that `meds-tab-model` logs is in-sample. The
    held-out predictions used by MEDS-DEV are not affected.
