# MOTOR, linear probe

See [the MOTOR overview](../README.md). Profile `probe`, ORA's default evaluation path:

1. `preprocess_data` and `pretrain` (once per dataset): conversion, tokenizer and MOTOR task, then MOTOR
    pretraining;
2. `infer_embeddings` (per task): the frozen model's representation at each labelled key's prediction time,
    for every split;
3. `train_probe` (per task): ORA's linear probe, a cross-validated logistic regression scored by AUROC, fitted
    on the train labels;
4. `predict_probe` (per task): applies the probe to the stored embeddings of the requested split.

## Resources

These configurations completed on the MEDS-DEV study cluster, under SLURM, with one job per task in an Apptainer
sandbox using node-local scratch. The tasks of a dataset share one pretraining job, which runs once and is then read by every task. Each row gives the CPUs and GPUs requested and the memory request most
tasks ran with, plus the largest request any completed task used when it differs. Memory is a request, not a
measured peak: SLURM's reported peak (MaxRSS) is not given, as memory-mapped data can make it exceed the
request of a job that completed. The suggested `--time` is 1.5 times the longest run, rounded up. The GPU model
was not recorded.

| Dataset | Pretraining job (once per dataset)                                      | Per-task job                                                          | Tasks completed |
| ------- | ----------------------------------------------------------------------- | --------------------------------------------------------------------- | --------------- |
| CDSL    | 1 GPU, 8 CPUs, 128 GB; `--time 30 min` (typical 11 min, longest 11 min) | 1 GPU, 8 CPUs, 64 GB; `--time 30 min` (typical 4 min, longest 14 min) | 23              |
| INSPIRE | 1 GPU, 8 CPUs, 256 GB; `--time 8 h` (typical 4.1 h, longest 4.1 h)      | 1 GPU, 8 CPUs, 128 GB; `--time 2 h` (typical 10 min, longest 43 min)  | 83              |
| MC-MED  | 1 GPU, 8 CPUs, 192 GB; `--time 4 h` (typical 1.7 h, longest 1.7 h)      | 1 GPU, 8 CPUs, 96 GB; `--time 30 min` (typical 5 min, longest 17 min) | 23              |
| NWICU   | 1 GPU, 8 CPUs, 192 GB; `--time 12 h` (typical 5.8 h, longest 5.8 h)     | 1 GPU, 8 CPUs, 96 GB; `--time 1 h` (typical 8 min, longest 30 min)    | 90              |
| PICdb   | 1 GPU, 8 CPUs, 128 GB; `--time 2 h` (typical 65 min, longest 65 min)    | 1 GPU, 8 CPUs, 64 GB; `--time 1 h` (typical 8 min, longest 32 min)    | 28              |
| Zigong  | 1 GPU, 8 CPUs, 128 GB; `--time 1 h` (typical 24 min, longest 24 min)    | 1 GPU, 8 CPUs, 64 GB; `--time 1 h` (typical 9 min, longest 26 min)    | 34              |

Not in the table yet:

- **MIMIC-IV, HIRID, eICU**: pretraining with a 1-GPU, 8-CPU, 256 GB, 2-day job. MOTOR's 20-epoch budget is about
    960,000 steps of 8192 tokens on MIMIC-IV (about 130 h), so the full preset of meds-algorithm-motor 0.1.9 stops
    training at 40 h (`pretrain.max_train_hours`) and publishes the best checkpoint. Preprocessing takes about 3 h
    on MIMIC-IV.
- **ALOTT**: not posable (no birth dates).
