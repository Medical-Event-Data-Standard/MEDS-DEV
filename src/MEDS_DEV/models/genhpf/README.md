# GenHPF Predictor for MEDS dataset

For detailed documentation for GenHPF model, please refer to [https://github.com/hoon9405/GenHPF](https://github.com/hoon9405/GenHPF).

## Resources

These configurations completed on the MEDS-DEV study cluster, under SLURM, with one job per task in an Apptainer
sandbox using node-local scratch. Each row gives the CPUs and GPUs requested and the memory request most
tasks ran with, plus the largest request any completed task used when it differs. Memory is a request, not a
measured peak: SLURM's reported peak (MaxRSS) is not given, as memory-mapped data can make it exceed the
request of a job that completed. The suggested `--time` is 1.5 times the longest run, rounded up. The GPU model
was not recorded.

| Dataset | Per-task job                                                         | Tasks completed |
| ------- | -------------------------------------------------------------------- | --------------- |
| CDSL    | 1 GPU, 8 CPUs, 128 GB; `--time 4 h` (typical 34 min, longest 89 min) | 9               |

## Known limitations

GenHPF encodes every number in an event's text with a digit-place embedding that only has room for 10 digits
before the decimal point. Numbers with more integer digits (i.e., values of 10,000,000,000 or larger) produce
out-of-range embedding indices, and training crashes with an index error. This applies to any run of digits
in the event text: numeric values, but also digits embedded in codes or text values. If your dataset contains
such values, clip or remove them before running this model.
