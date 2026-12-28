# EveryQuery (zero-shot)

[EveryQuery](https://github.com/payalchandak/EveryQuery) is a model that answers questions about a
patient's future from the record so far: "given the record up to the prediction time, does code *c* occur in
window *W*, given these answers about earlier windows?". It is pretrained self-supervised, on the dataset
alone. Here it is used **zero-shot**: it is never trained on a task's labels.

The model is run through the
[`meds-algorithm-everyquery`](https://pypi.org/project/meds-algorithm-everyquery/) package, which was
generated from the [MEDS algorithm template](https://github.com/McDermottHealthAI/MEDS_algorithm_template).

## How a task is answered

A task is given to the model as its ACES criteria file and the dataset's predicates, not as labels:

1. the criteria are translated into EveryQuery queries: the label becomes one window, and criteria that
    must hold become conditioning queries with forced answers;
2. EveryQuery scores the queries for each prediction time;
3. the scores are decoded into one probability per prediction time.

The task that is answered is not always exactly the task that was asked. Every difference (for example a
value threshold that falls inside a value bin, or a criterion that cannot be expressed) is recorded in
`relaxations.yaml`, next to the predictions, together with the quantity that was decoded. The intermediate
plan, query grid and raw scores are kept in `bundle/`.

## Steps

It uses the `zero_shot_direct` profile:

1. `preprocess_data` (run once per dataset and shared by every task): tensorizes the dataset and builds the
    code ontology. The vocabulary and the value bins are fitted on the train split;
2. `pretrain` (run once per dataset and shared by every task): samples query sequences on the train and
    tuning splits and trains the model, without any task or label;
3. `predict_zero_shot_direct` (per task): translates the task, scores it and decodes the predictions.

Running several tasks with the same `output_dir` therefore pretrains the model once.

## Requirements and settings

- The package requires **Python 3.12**; `model.yaml` sets `python: "3.12"`, so the model's environment is
    built with that version whatever interpreter MEDS-DEV runs on.
- A full run uses [`full_config.yaml`](full_config.yaml): EveryQuery's own defaults (codes seen in at least
    1000 subjects, subjects with at least 10 events, and EveryQuery's production training configuration),
    except that pretraining logs to no external service. EveryQuery's production configuration logs to
    Weights & Biases and refuses to start without a W&B entity, so the logger is turned off
    (`trainer.logger=false`). Pretraining needs a GPU at that scale.
- A full run caps pretraining's labeling pool at 8 workers (`sampler.max_workers: 8`). EveryQuery otherwise sizes it
    from `$SLURM_CPUS_PER_TASK` or, failing that, every core of the node: in a sandbox that clears the environment
    that was 192 workers, which ran out of 256 GB on HIRID and MIMIC-IV.
- A demo run (`demo=True`) uses [`demo_config.yaml`](demo_config.yaml): a small model trained for 5 epochs
    on CPU, with the code and subject filters lowered for demo-sized datasets. Its predictions only show
    that the pipeline runs.
- A demo run also limits preprocessing to one polars thread (`POLARS_MAX_THREADS=1`). EveryQuery's
    preprocessing is memory-hungry with several threads: on the eICU demo (54 MB of data) it peaks at about
    15 GB with two or more threads, and at about 5 GB with one. A full run does not set this limit, so plan
    its memory accordingly, or set `POLARS_MAX_THREADS` yourself.

## Resources

These configurations completed on the MEDS-DEV study cluster, under SLURM, with one job per task in an Apptainer
sandbox using node-local scratch. The tasks of a dataset share one pretraining job, which runs once and is then read by every task. Each row gives the CPUs and GPUs requested and the memory request most
tasks ran with, plus the largest request any completed task used when it differs. Memory is a request, not a
measured peak: SLURM's reported peak (MaxRSS) is not given, as memory-mapped data can make it exceed the
request of a job that completed. The suggested `--time` is 1.5 times the longest run, rounded up. The GPU model
was not recorded.

| Dataset  | Pretraining job (once per dataset)                                  | Per-task job                                                             | Tasks completed |
| -------- | ------------------------------------------------------------------- | ------------------------------------------------------------------------ | --------------- |
| CDSL     | 1 GPU, 8 CPUs, 128 GB; `--time 4 h` (typical 2.1 h, longest 2.1 h)  | 1 GPU, 8 CPUs, 64 GB; `--time 30 min` (typical \<1 min, longest \<1 min) | 23              |
| INSPIRE  | 1 GPU, 8 CPUs, 256 GB; `--time 8 h` (typical 2.7 h, longest 2.7 h)  | 1 GPU, 8 CPUs, 128 GB; `--time 30 min` (typical 1 min, longest 2 min)    | 74              |
| MIMIC-IV | 1 GPU, 8 CPUs, 256 GB; `--time 12 h` (typical 7.8 h, longest 7.8 h) | 1 GPU, 8 CPUs, 192 GB; `--time 30 min` (typical 3 min, longest 8 min)    | 129             |
| NWICU    | 1 GPU, 8 CPUs, 192 GB; `--time 4 h` (typical 2.2 h, longest 2.2 h)  | 1 GPU, 8 CPUs, 96 GB; `--time 30 min` (typical \<1 min, longest 2 min)   | 90              |
| PICdb    | 1 GPU, 8 CPUs, 128 GB; `--time 4 h` (typical 2.1 h, longest 2.1 h)  | 1 GPU, 8 CPUs, 64 GB; `--time 30 min` (typical \<1 min, longest 3 min)   | 28              |
| Zigong   | 1 GPU, 8 CPUs, 128 GB; `--time 4 h` (typical 2.2 h, longest 2.2 h)  | 1 GPU, 8 CPUs, 64 GB; `--time 30 min` (typical \<1 min, longest \<1 min) | 34              |

Not in the table yet:

- **HIRID**: pretraining with a 1-GPU, 8-CPU, 256 GB job has not completed (Stage 4M).
- On large datasets, cap the labeling pool with `sampler.max_workers` (8 here). Without it, EveryQuery sizes the
    pool from the node's core count when the sandbox hides SLURM's CPU allocation, and it ran out of 256 GB with 192
    workers on HIRID and MIMIC-IV.

## Known limitations

- Only the `tuning` and `held_out` splits can be predicted: the `train` split is the pretraining data.
- Codes rarer than the code filter are not in the vocabulary, so a task whose label matches no vocabulary
    code cannot be posed and fails.
- Prediction times with no earlier event cannot be scored; they get the mean of the scored probabilities,
    and their number is recorded in `coverage.json`.
- A value threshold that falls inside a value bin loses that bin.
