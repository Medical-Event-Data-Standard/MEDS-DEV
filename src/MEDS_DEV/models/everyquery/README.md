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
- Datasets with very large shards are re-sharded. EveryQuery's preprocessing and pretraining's labeling hold one
    whole input shard in memory, and shard sizes are set by each dataset's ETL. Before preprocessing,
    [`shard_plan.py`](shard_plan.py) reads the shards' row counts and subject IDs. It adds `do_reshard: true` and
    an `n_subjects_per_shard` to the configuration when the largest shard holds more than 9,000,000 measurements;
    `n_subjects_per_shard` is chosen so that a shard of average subjects holds about that many. All three steps
    read the configuration it writes (`config.yaml` in the preprocessing output). On ALOTT, whose 4 shards hold up
    to 21M measurements, preprocessing reached 256 GB and aborted without re-sharding. Of the datasets on the
    cluster this was checked on, ALOTT, INSPECT-OMOP, MC-MED and HIRID are re-sharded, and the others run with
    the configuration unchanged.
- A demo run (`demo=True`) uses [`demo_config.yaml`](demo_config.yaml): a small model trained for 5 epochs
    on CPU, with the code and subject filters lowered for demo-sized datasets. Its predictions only show
    that the pipeline runs.
- A demo run also limits preprocessing to one polars thread (`POLARS_MAX_THREADS=1`). EveryQuery's
    preprocessing is memory-hungry with several threads: on the eICU demo (54 MB of data) it peaks at about
    15 GB with two or more threads, and at about 5 GB with one. A full run does not set this limit, so plan
    its memory accordingly, or set `POLARS_MAX_THREADS` yourself.
- Prediction (from 0.1.4) reads only the index's subjects to find which rows have history at the prediction time,
    on polars' streaming engine. Up to 0.1.3 every task's prediction grouped every subject's events of every split
    in memory: about 27 GB per task on MIMIC-IV, whatever the task.

## Known limitations

- Only the `tuning` and `held_out` splits can be predicted: the `train` split is the pretraining data.
- Codes rarer than the code filter are not in the vocabulary, so a task whose label matches no vocabulary
    code cannot be posed and fails.
- Prediction times with no earlier event cannot be scored; they get the mean of the scored probabilities,
    and their number is recorded in `coverage.json`.
- A value threshold that falls inside a value bin loses that bin.
