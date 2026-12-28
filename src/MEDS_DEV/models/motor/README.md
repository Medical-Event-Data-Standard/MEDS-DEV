# MOTOR

[MOTOR](https://proceedings.iclr.cc/paper_files/paper/2024/hash/b36554b97da741b1c48c9de05c73993e-Abstract-Conference.html)
is a foundation model over a patient's event timeline, pretrained without labels to predict the time to
thousands of future events (a piecewise-exponential time-to-event head). This implementation follows ORA
([zilinjing/femr_chao_meds_v3](https://github.com/zilinjing/femr_chao_meds_v3)), a FEMR-based MOTOR codebase.

Both models below run the [`meds-algorithm-motor`](https://pypi.org/project/meds-algorithm-motor/) package
(pinned to `0.1.12`, [source](https://github.com/florian6973/meds-algorithm-motor)), built with the
[MEDS algorithm template](https://github.com/McDermottHealthAI/MEDS_algorithm_template). The package vendors
ORA `5adf7c6` with two later FEMR fixes applied; its README lists every source file and change. These
directories hold no code: each `model.yaml` calls the package's `motor` command with one profile.

| Model             | Profile    | What it is                                                                                |
| ----------------- | ---------- | ----------------------------------------------------------------------------------------- |
| [`motor/ft`](ft/) | `finetune` | The pretrained model with a two-class head, every parameter updated on the task's labels. |
| [`motor/lp`](lp/) | `probe`    | ORA's linear probe: a logistic regression on the frozen pretrained representation.        |

MOTOR used zero-shot, from its pretraining head and with no task-specific training, is a separate model:
[`motor_plus`](../motor_plus/).

## Shared steps

- `preprocess_data` (once per dataset): conversion to a `meds_reader` database, a flat ontology, and the
    tokenizer and MOTOR task (the set of time-to-event targets), fitted on the train split.
- `pretrain` (once per dataset): MOTOR pretraining with ORA's settings (an 11-layer, 768-wide transformer,
    early stopping on the tuning split). Each model directory pretrains its own copy: MEDS-DEV does not share
    a step between models.

`demo=True` uses the package's smoke-sized preset (`motor preset demo_True`: 2 layers, 60 pretraining
steps, every step on CPU if no GPU is visible). It is a smoke test, not a scientific setting.

## Requirements and settings

- Linux x86_64 only: `xformers` and `meds_reader` publish no wheels elsewhere. `model.yaml` sets
    `python: "3.12"` (the package supports 3.11 and 3.12).
- A full run needs a GPU: fine-tuning and embedding default to `cuda:0`, as in ORA.
- Runs are bit-for-bit reproducible on CPU for a fixed seed.

## Known limitations

- The ontology is flat (ORA's Athena hierarchy is not used), and MOTOR's task-family filter is off; both
    follow the ported repositories and are marked provisional in the package's
    [implementation report](https://github.com/florian6973/meds-algorithm-motor/blob/main/IMPLEMENTATION_REPORT.md).
- The model places one position per gap between two events. A label with no position at exactly its
    prediction time (a second label in the same gap, which is most labels of an hourly task) is scored from
    the latest position at or before that time, ORA's own many-to-one join (`uncovered_key_policy=asof` in
    both presets, since `0.1.1`). A label with no earlier position at all (before the subject's first
    in-vocabulary event) is left out of the probe's fit, as ORA's `linear_probe.py` does, and receives the
    training prevalence at prediction time (`unreachable_key_policy`, since `0.1.2`). Both counts are
    recorded in the step summaries.
- A fine-tune whose tuning loss never plateaued is refused at predict time unless explicitly allowed.
- Pretraining stops its training loop at 40 h and publishes the best checkpoint by validation loss
    (`pretrain.max_train_hours`, since `0.1.9`), so large datasets train for fewer than the 20 epochs of the
    learning-rate schedule. Batches are built by data-loader workers, one per CPU of the job but one, each
    with a single thread (`pretrain.dataloader_num_workers: auto`, since `0.1.10`).
- The linear probe standardises the frozen representation with the train split's statistics (ORA passes it
    raw) and runs up to 5000 lbfgs iterations. A probe that still does not converge is scored, not refused,
    and its convergence report is kept in the step summaries (since `0.1.3`).
- MOTOR (ORA) needs every subject's birth date. A dataset with no `MEDS_BIRTH` event at all (ALOTT) gets a
    synthetic birth per subject at midnight the day before its first timed event, so age-based features measure
    time since the first record (`preprocess.missing_birth: synthesize_if_absent`, since `0.1.12`). A dataset
    with births is used unchanged: its few subjects without one are left out of pretraining, as before.
