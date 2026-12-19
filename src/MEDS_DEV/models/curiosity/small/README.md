# Curiosity, small

Curiosity-0826 with the Curiosity-S shape of the 0226 paper: 6 layers, width 768, 12 heads (62M parameters at its 7,105-token vocabulary), run through
[`meds-algorithm-curiosity`](https://pypi.org/project/meds-algorithm-curiosity/) (`size: small` in
[`config.yaml`](config.yaml)). See the [family README](../README.md) for how a task is answered, the settings and
the known limitations.

## Resources

These configurations completed on the MEDS-DEV study cluster, under SLURM, with one job per task in an Apptainer
sandbox using node-local scratch. The tasks of a dataset share one pretraining job, which runs once and is then read by every task. Each row gives the CPUs and GPUs requested and the memory request most
tasks ran with, plus the largest request any completed task used when it differs. Memory is a request, not a
measured peak: SLURM's reported peak (MaxRSS) is not given, as memory-mapped data can make it exceed the
request of a job that completed. The suggested `--time` is 1.5 times the longest run, rounded up. The GPU model
was not recorded.

| Dataset | Pretraining job (once per dataset)                                      | Per-task job                                                                              | Tasks completed |
| ------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- | --------------- |
| CDSL    | 1 GPU, 8 CPUs, 128 GB; `--time 30 min` (typical 17 min, longest 17 min) | 1 GPU, 8 CPUs, 32 GB (largest used: 64 GB); `--time 24 h` (typical 36 min, longest 9.9 h) | 21              |
| Zigong  | 1 GPU, 8 CPUs, 128 GB; `--time 30 min` (typical 18 min, longest 18 min) | 1 GPU, 4 CPUs, 64 GB; `--time 1 h` (typical 6 min, longest 30 min)                        | 33              |
