# MOTOR+ (zero-shot MOTOR)

[MOTOR](https://proceedings.iclr.cc/paper_files/paper/2024/hash/b36554b97da741b1c48c9de05c73993e-Abstract-Conference.html)
is pretrained, without labels, to predict the time to thousands of future events. MOTOR+ uses that
pretraining head **zero-shot**: one pretrained backbone answers each task directly, and is never trained on a
task's labels. For MOTOR trained or probed on a task's labels, see [`motor`](../motor/).

The model is run through the
[`meds-algorithm-motor-plus`](https://pypi.org/project/meds-algorithm-motor-plus/) package (pinned to
`0.1.0`, [source](https://github.com/florian6973/meds-algorithm-motor-plus)), generated from the
[MEDS algorithm template](https://github.com/McDermottHealthAI/MEDS_algorithm_template). Pretraining is
ported from [femr_runner](https://github.com/gkondas/femr_runner) (FEMR 0.2.4), with its configuration as
defaults; the task translation is a fork of aces-to-motor kept in the package.

## How a task is answered

A task is given to the model as its ACES criteria file and the dataset's predicates, not as labels:

1. the criteria are translated into a time-to-event query over the codes MOTOR was pretrained to predict;
2. MOTOR's pretraining head scores the query for each prediction time (hazards);
3. the hazards are decoded into one probability per prediction time.

The task that is answered is not always exactly the task that was asked. Every difference is recorded in
`relaxations.yaml`, next to the predictions, with the translation bundle.

## Steps

It uses the `zero_shot_direct` profile:

1. `preprocess_data` (once per dataset, shared by every task): conversion to a `meds_reader` database and a
    flat ontology;
2. `pretrain` (once per dataset, shared by every task): tokenizer and MOTOR task fitted on the train split,
    then MOTOR pretraining, without any task or label;
3. `predict_zero_shot_direct` (per task): translates the task, scores it and decodes the predictions.

## Requirements and settings

- The package requires **Python 3.12** and Linux; `model.yaml` sets `python: "3.12"`.
- The task translation needs `meds>=0.4`, which FEMR 0.2.4 does not allow, so it runs in a second, pinned
    environment. The package builds it with `uv`, from PyPI, the first time `predict_zero_shot_direct` runs
    (cached under `~/.cache/motor_plus/`), so that step needs network access.
- A full run uses femr_runner's configuration (an 8-layer, 768-wide model, a 12,000-code vocabulary,
    8,192 time-to-event tasks); pretraining needs a GPU at that scale.
- A demo run (`demo=True`) uses [`demo_config.yaml`](demo_config.yaml): femr_runner's tokenizer, task head
    and window with a small architecture and 5 training steps. Its predictions only show that the pipeline
    runs.
- Runs are bit-for-bit reproducible on CPU for a fixed seed.

## Known limitations

- Pretraining places one window per subject at its end (femr's own windowing); femr_runner's exact
    windowing is off by default because its batch building is quadratic in history length.
