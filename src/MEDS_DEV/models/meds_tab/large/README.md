# MEDS-Tab Large Model

This model runs the MEDS-Tab library (`meds-tab==0.7.4`) with its defaults:

- `meds-tab-tabularize` over every code seen at least 10 times in the training split, with the default time
    windows (2 hours, 12 hours, 1 day, 7 days, 30 days, and the full history) and aggregations
    (`static/present`, `code/count`, `code/recency`, `value/sum`, `value/min`, `value/max`);
- `meds-tab-model`, which trains a single `medsboost` classifier (MEDS-Tab's gradient-boosted trees) with its
    default hyperparameters, without a hyperparameter sweep.

## Resources

These configurations completed on the MEDS-DEV study cluster, under SLURM, with one job per task in an Apptainer
sandbox using node-local scratch. Each row gives the CPUs and GPUs requested and the memory request most
tasks ran with, plus the largest request any completed task used when it differs. Memory is a request, not a
measured peak: SLURM's reported peak (MaxRSS) is not given, as memory-mapped data can make it exceed the
request of a job that completed. The suggested `--time` is 1.5 times the longest run, rounded up. The GPU model
was not recorded.

| Dataset      | Per-task job                                                                                      | Tasks completed |
| ------------ | ------------------------------------------------------------------------------------------------- | --------------- |
| ALOTT        | CPU only, 8 CPUs, 32 GB (largest used: 64 GB); `--time 30 min` (typical \<1 min, longest 7 min)   | 31              |
| CDSL         | CPU only, 8 CPUs, 32 GB; `--time 30 min` (typical \<1 min, longest \<1 min)                       | 24              |
| EHRShot-OMOP | CPU only, 8 CPUs, 32 GB; `--time 30 min` (typical 2 min, longest 5 min)                           | 24              |
| eICU         | CPU only, 8 CPUs, 32 GB (largest used: 256 GB); `--time 4 h` (typical 2 min, longest 2.2 h)       | 40              |
| HIRID        | CPU only, 8 CPUs, 32 GB; `--time 30 min` (typical 1 min, longest 5 min)                           | 34              |
| INSPIRE      | CPU only, 8 CPUs, 32 GB (largest used: 64 GB); `--time 30 min` (typical 1 min, longest 4 min)     | 85              |
| MC-MED       | CPU only, 8 CPUs, 32 GB (largest used: 48 GB); `--time 30 min` (typical \<1 min, longest 2 min)   | 25              |
| MIMIC-IV     | CPU only, 8 CPUs, 32 GB (largest used: 256 GB); `--time 8 h` (typical 4 min, longest 4.3 h)       | 170             |
| MOVER        | CPU only, 8 CPUs, 32 GB; `--time 30 min` (typical 1 min, longest 8 min)                           | 50              |
| NWICU        | CPU only, 8 CPUs, 32 GB (largest used: 256 GB); `--time 30 min` (typical \<1 min, longest 12 min) | 90              |
| PICdb        | CPU only, 8 CPUs, 32 GB (largest used: 256 GB); `--time 30 min` (typical \<1 min, longest 9 min)  | 29              |
| Zigong       | CPU only, 8 CPUs, 32 GB (largest used: 256 GB); `--time 30 min` (typical \<1 min, longest 1 min)  | 35              |

Not in the table: on eICU the hourly tasks ran out of memory, and on MIMIC-IV they need more than 443 GB of
scratch disk.
