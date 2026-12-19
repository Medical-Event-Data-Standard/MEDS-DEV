# MEDS-DEV: Establishing Reproducibility and Comparability in Health AI

[![PyPI - Version](https://img.shields.io/pypi/v/MEDS-DEV)](https://pypi.org/project/MEDS-DEV/)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2FMedical-Event-Data-Standard%2FMEDS-DEV%2Fmain%2Fpyproject.toml&logo=python&logoColor=white)](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/blob/main/pyproject.toml)
[![MEDS v0.4](https://img.shields.io/badge/MEDS-0.4-blue)](https://medical-event-data-standard.github.io/)
[![Tests](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/actions/workflows/tests.yaml/badge.svg?branch=main)](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/actions/workflows/tests.yaml?query=branch%3Amain)
[![codecov](https://codecov.io/gh/Medical-Event-Data-Standard/MEDS-DEV/graph/badge.svg?token=5RORKQOZF9)](https://codecov.io/gh/Medical-Event-Data-Standard/MEDS-DEV)
[![Code Quality](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/actions/workflows/code-quality-main.yaml/badge.svg?branch=main)](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/actions/workflows/code-quality-main.yaml?query=branch%3Amain)
[![uv](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fastral-sh%2Fuv%2Fmain%2Fassets%2Fbadge%2Fv0.json)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fastral-sh%2Fruff%2Fmain%2Fassets%2Fbadge%2Fv2.json)](https://github.com/astral-sh/ruff)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit)
[![Hydra](https://img.shields.io/badge/Config-Hydra_1.3-89b8cd)](https://hydra.cc/)
[![License](https://img.shields.io/github/license/Medical-Event-Data-Standard/MEDS-DEV)](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/blob/main/LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/blob/main/CONTRIBUTORS.md)
[![Contributors](https://img.shields.io/github/contributors/Medical-Event-Data-Standard/MEDS-DEV)](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/graphs/contributors)

Benchmark status:

[![Datasets](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FMedical-Event-Data-Standard%2FMEDS-DEV%2F_web%2Fbadges%2Fdatasets.json)](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/tree/main/src/MEDS_DEV/datasets)
[![Tasks](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FMedical-Event-Data-Standard%2FMEDS-DEV%2F_web%2Fbadges%2Ftasks.json)](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/tree/main/src/MEDS_DEV/tasks)
[![Models](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FMedical-Event-Data-Standard%2FMEDS-DEV%2F_web%2Fbadges%2Fmodels.json)](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/tree/main/src/MEDS_DEV/models)

The MEDS Decentralized, Extensible Validation (MEDS-DEV) system is a new kind of benchmark for Health AI that
has three key differences from existing systems:

1. **Reproducibility first**: MEDS-DEV is built for the [MEDS](https://medical-event-data-standard.github.io/)
    Health AI ecosystem, and all model training recipes submitted to MEDS-DEV should, in theory, be
    transportable to any MEDS-compliant dataset. _This means you can take any of the models profiled here and
    try them on your data as baselines for your papers!_ Similarly, all task definitions are
    [ACES](https://eventstreamaces.readthedocs.io/en/latest/) task configuration files, and should be
    extractable on any compatible dataset, provided the local data owner can identify the right predicates
    needed for each given task.
2. **Decentralized Benchmarking**: MEDS-DEV is built for the real world of health data -- a world of
    fragmented, decentralized access to data where experiments over key datasets must be run by local
    collaborators with access to those datasets, not by model authors. But even though datasets are fragmented,
    MEDS-DEV shows that results, reproducible training recipes, and insights don't have to be. _This means we
    encourage you to upload new task definitions or new models that you've only profiled on a subset of
    datasets, as long as you provide the training recipes and task definitions!_ In time, we can "complete" the
    landscape of comparisons over datasets, tasks, and models, and MEDS-DEV is developing methods to produce
    generalizable insights even from decentralized results.
3. **Extensible Predictive Landscape**: Health AI isn't a field defined by one, two, or even a dozen
    prediction targets. We have myriad tasks of interest across all areas of clinical care, with tasks further
    changing over time as new diseases or health needs emerge across the world. MEDS-DEV is built to help us
    operationalize these different needs through the common, extensible repository of task definitions
    contained here. _This means you can add new tasks to MEDS-DEV, and we encourage you to do so!_ Adding new
    tasks, even with no supported datasets, gives the community an opportunity to comment, critique, and refine
    these task definitions so that we can collectively operationalize what is worth studying in Health AI.

Beyond these factors, MEDS-DEV also aims to make it easier to perform meaningful, fair comparisons across AI
systems, with standardized baselining systems that can be used on any task and dataset, a consistent
evaluation paradigm to provide a common currency for comparison, and a commitment to open science,
transparency, and reproducibility to help drive the field forward.

To see supported MEDS-DEV tasks, datasets, and models, see the links below:

1. [Tasks](src/MEDS_DEV/tasks)
2. [Datasets](src/MEDS_DEV/datasets)
3. [Models](src/MEDS_DEV/models)

Note that this repository is _not_ a place where functional code is stored. Rather, this repository stores
configuration files, training recipes, results, etc. for the MEDS-DEV benchmarking effort -- runnable code
will often come from other repositories, with operationalized instructions on how to leverage that external
code in the given entry points for those models.

To see how to use and contribute to MEDS-DEV, see the sections below!

## Installation

MEDS-DEV supports Python 3.11, 3.12, and 3.13; use Python 3.11 to run benchmarks. Dataset ETLs and models
run in virtual environments built with the same Python version as MEDS-DEV, and the end-to-end tests only
run them on 3.11. Python 3.14 is not supported yet, because `hydra-core` 1.3, which every MEDS-DEV command
uses, crashes on 3.14.

If you just want to reproduce MEDS-DEV models and tasks over public or your own, local datasets, you can
install MEDS-DEV from [PyPI](https://pypi.org/project/MEDS-DEV/) via `pip install MEDS-DEV`.

If you want to _contribute new models, tasks, or datasets_ to MEDS-DEV, you need to fork this repository,
clone your fork, and then install the repository locally in "editable" mode via `uv sync` (see
[`CONTRIBUTORS.md`](CONTRIBUTORS.md)).
This will let you prepare your PR code and run the tests to ensure your contributions are valid and
transportable across MEDS-DEV datasets and tasks.

> [!WARNING]
> MEDS-DEV supports Linux and macOS only; native Windows is not supported. MEDS-DEV runs dataset and model
> commands through `bash` in POSIX-style virtual environments, which do not work natively on Windows. On a
> Windows machine, run MEDS-DEV inside the [Windows Subsystem for Linux
> (WSL)](https://learn.microsoft.com/windows/wsl/) instead.

## Using Existing MEDS-DEV Datasets, Tasks, or Models

To reproduce a MEDS-DEV result (or transport a MEDS-DEV result to your local dataset), you will generally need
to perform the following four steps:

1. Build the target dataset in MEDS format (if it is not already built).
2. Extract the task(s) of interest from that dataset.
3. Train the model(s) of interest on the extracted task(s) and make predictions for the test set. This may
    involve both unsupervised training (a.k.a. pre-training) and supervised training (a.k.a. fine-tuning),
    depending on the model.
4. Evaluate the predictions of the model(s) over the task(s) for the given dataset.

MEDS-DEV has helper functions to help you easily perform all of these steps.

### Building a dataset

> [!NOTE]
> If your dataset is already extracted in the MEDS format, you can skip this step and assume that
> `$DATASET_DIR` points to the directory containing your MEDS-formatted dataset.

To build a supported dataset that you have access to in the MEDS format at the specified version used in
MEDS-DEV, you can use the `meds-dev-dataset` helper:

```bash
meds-dev-dataset dataset=$DATASET_NAME output_dir=$DATASET_DIR
```

where `DATASET_NAME` is the name of the dataset you want to build and `OUTPUT_DIR` is the directory where you
want to store the final, MEDS-formatted dataset.

If you have already downloaded the raw source data, point the builder at it to avoid downloading it again:

```bash
meds-dev-dataset dataset=$DATASET_NAME output_dir=$DATASET_DIR raw_input_dir=/path/to/downloaded/data
```

If the directory is empty, the ETL downloads the data into it (for datasets whose ETL can download), so it can
be reused for later builds. If `raw_input_dir` is omitted, the raw data is downloaded to a temporary directory
that is removed after the build. `do_overwrite=True` never deletes `raw_input_dir`.

> [!NOTE]
> Note that you can also specify `demo=True` to build a demo version of this dataset (if supported) for ease
> of testing the pipeline and your downstream code. A result from a demo build is recorded under the dataset's
> demo name (`MIMIC-IV-demo`), never the full dataset's, and so are the cohort stats hosted for it (see
> [`cohort_stats/`](cohort_stats/README.md)).

> [!NOTE]
> Note that here, `$DATASET_NAME` is the entire, slash-separated path from `src/MEDS_DEV/datasets/` to the
> directory containing the dataset's `commands.yaml` and `README.md` files. This name is a unique identifier
> for MEDS-DEV datasets so that the right task-specific predicates can be used and that it is clear what
> results were built on what dataset.

### Extracting a task

> [!NOTE]
> If your task labels are already extracted in the MEDS format, you can skip this step and assume that
> `$LABELS_DIR` points to the directory containing your MEDS-formatted task labels for the specific task of
> interest.

> [!NOTE]
> MEDS-DEV currently only supports binary classification tasks.

To extract a task from a dataset, you can use the `meds-dev-task` helper:

```bash
meds-dev-task task=$TASK_NAME dataset=$DATASET_NAME output_dir=$LABELS_DIR dataset_dir=$DATASET_DIR
```

where `$TASK_NAME` is the name of the task you want to extract, `$DATASET_NAME` is the name of the dataset you
are extracting from (this name is used to locate the right `predicates.yaml` file for the task),
`$DATASET_DIR` is the root directory for the MEDS-compliant dataset, and `$LABELS_DIR` is the directory where
you want to store the extracted task labels. The output will be a set of parquet files in the
[meds](https://github.com/Medical-Event-Data-Standard/meds) label format.

> [!WARNING]
> Right now, we don't have a good way to point to predicates files on disk that are used for datasets not yet
> configured for MEDS-DEV. File a new or up-vote any existing relevant GitHub issues for this functionality if
> it would be helpful for you! In general, we encourage that, eventually, any dataset over which MEDS-DEV
> results are reported publicly (e.g., in a publication) be added to MEDS-DEV (this does not necessitate data
> release -- merely that you include the predicate definitions used linked to a unique name, and ideally to
> the code you use to build the MEDS view of these data so others at your site can contribute in a
> reproducible way).

> [!NOTE]
> Note that here, `$TASK_NAME` is the entire, slash-separated path from `src/MEDS_DEV/tasks/` to the
> task configuration file. This name is a unique identifier for MEDS-DEV tasks.

> [!NOTE]
> Note that _it is guaranteeably true that not all tasks will be appropriate for or supported on all
> datasets._ Some tasks are only suited for certain clinical populations, which may not exist on all datasets.
> We're still figuring out the best way to operationalize this formally, but for now, please be cognizant of
> whether or not a task should be used on your dataset, and if you have ideas on this, don't hesitate to weigh
> in on [the GitHub Issue](https://github.com/Medical-Event-Data-Standard/MEDS-DEV/issues/60) about this!

### Using a model

> [!NOTE]
> MEDS-DEV is not about (for now) assessing the generalizability of fully pre-trained models from site A to
> site B. Instead, it is about assessing the generalizability of model _training recipes_ (e.g., algorithms).
> This section reflects that by giving instructions on how you can use MEDS-DEV to train a model from scratch
> on an included or your custom dataset.

To train a model on a task and make predictions, use the `meds-dev-model` helper:

```bash
meds-dev-model model=$MODEL_NAME dataset_dir=$DATASET_DIR dataset_name=$DATASET_NAME \
	task_name=$TASK_NAME labels_dir=$LABELS_DIR output_dir=$RUN_DIR
```

Here, `$MODEL_NAME` is the name of the model you want to train within the MEDS-DEV ecosystem, and `$RUN_DIR`
is an experiment directory that can be shared by many runs. Some models also need the dataset's predicates
file, passed as `predicates_path=$PREDICATES`.

A model is a list of _steps_, for example `preprocess_data`, `pretrain`, `train_finetune` and
`predict_finetune`. The command above runs all of them in order; each step reads the outputs of the earlier
steps it needs. The step names are those of the model's [profile](#modelyaml), and they determine a step's
scope:

| Scope     | Steps                         | Receives the task's labels? | Runs                                   |
| --------- | ----------------------------- | --------------------------- | -------------------------------------- |
| `dataset` | `preprocess_data`, `pretrain` | no                          | once per dataset, shared by every task |
| `task`    | every other step              | yes                         | once per task                          |

The last step of a profile is the model's _predict step_. Steps are stored under
`$RUN_DIR/$DATASET_NAME/`:

```
_shared/<step>/output/        # dataset-scoped steps, shared by every task
<task_name>/<step>/output/    # task-scoped steps
<task_name>/predict/output/   # the predict step (held-out split)
```

so the predictions to evaluate are in `$RUN_DIR/$DATASET_NAME/$TASK_NAME/predict/`. MEDS-DEV keeps its own
files (`cmd.sh` and the `.done` marker of a finished step) in `<step>/`, next to the step's `output/`.
`dataset_name` must always be set, and `task_name` with `labels_dir` (or `tasks` with `labels_root`, see
below) whenever task-scoped steps run.

> [!NOTE]
> If you're a model creator, don't worry that you'll have to conform to this API -- this is just the API for
> model users, and internally MEDS-DEV wraps this API into whatever custom scripts and calls you need your
> model to take to train and predict. See the section below about "Contributing" for more details!

#### Reusing task-independent steps across several tasks

Dataset-scoped steps (e.g., pre-training) do not depend on the task, and a step that already finished in
`output_dir` is not run again. To run a model on several tasks, use the same `output_dir` for all of them:
the dataset-scoped steps run for the first task only.

```bash
for TASK_NAME in $TASKS; do
	meds-dev-task task=$TASK_NAME dataset=$DATASET_NAME dataset_dir=$DATASET_DIR output_dir=$LABELS_ROOT/$TASK_NAME

	meds-dev-model model=$MODEL_NAME dataset_dir=$DATASET_DIR dataset_name=$DATASET_NAME \
		task_name=$TASK_NAME labels_dir=$LABELS_ROOT/$TASK_NAME output_dir=$RUN_DIR

	meds-dev-evaluation predictions_dir=$RUN_DIR/$DATASET_NAME/$TASK_NAME/predict \
		output_dir=$RUN_DIR/$DATASET_NAME/$TASK_NAME/evaluation
done
```

You can also run several tasks in one call; the labels of each task are read from `labels_root/<task>`:

```bash
meds-dev-model model=$MODEL_NAME dataset_dir=$DATASET_DIR dataset_name=$DATASET_NAME \
	'tasks=[task_a,task_b]' labels_root=$LABELS_ROOT output_dir=$RUN_DIR
```

Shared steps are locked while they run, so tasks can also run at the same time on the same `output_dir`:
the second run waits for the first to finish the shared step, then reuses it. To reuse the dataset-scoped
steps of a run that lives in _another_ directory, set `model_initialization_dir` to that run's `output_dir`.

Passing `task_name` (or `tasks`) also lets models that use `{task_criteria_path}` (e.g., zero-shot models)
receive the task's registered criteria file; set `task_criteria_path` to use another file.

#### Running only some steps

By default every step runs. To run part of a model, name the steps to run; the steps they need are run too,
unless they already finished:

```bash
# Dataset-scoped steps only (no task needed), e.g. to pre-train
meds-dev-model model=$MODEL_NAME dataset_dir=$DATASET_DIR dataset_name=$DATASET_NAME \
	'steps=[pretrain]' output_dir=$RUN_DIR

# Predict another split; the predictions are stored under <task_name>/predict.tuning/
meds-dev-model ... 'steps=[predict_finetune]' split=tuning

# Use an existing output directory for a step instead of running it
meds-dev-model ... 'steps=[predict_finetune]' +step_dirs.pretrain=/path/to/pretrain/output

# Run with a configuration of the model's own settings, for models whose steps use {model_config}
# (e.g., one run of a scaling study); use a separate output_dir per configuration
meds-dev-model ... 'steps=[pretrain]' model_config=/path/to/run_config.yaml
```

#### Overwriting

`overwrite` chooses which step directories are cleared before the steps run:

- `overwrite=none` (the default) clears nothing; finished steps are skipped.
- `overwrite=task` clears this run's task-scoped steps and keeps the shared dataset-scoped steps.
- `overwrite=all` (or `do_overwrite=true`) clears every step this run executes, including shared ones, which
    other tasks' results were computed from.

Nothing else in `output_dir` is deleted: other tasks' steps, the logs and the model's virtual environment
are kept.

### Evaluating predictions

To evaluate the predictions of a model on a task, you can use the `meds-dev-evaluation` helper. Point it
at your predictions in one of two ways:

```bash
# A directory of predictions, such as the predict directory of a `meds-dev-model` run
# ($RUN_DIR/$DATASET_NAME/$TASK_NAME/predict):
meds-dev-evaluation predictions_dir=$PREDICTIONS_DIR output_dir=$EVALUATION_DIR

# A single predictions parquet file:
meds-dev-evaluation predictions_path=$PREDICTIONS_DIR/predictions.parquet output_dir=$EVALUATION_DIR
```

`predictions_dir` must be a directory: it is expanded to `predictions_path=$PREDICTIONS_DIR/**/*.parquet`,
so _every_ parquet file anywhere below that directory is read and evaluated together. Don't point it at a
directory that also holds other parquet files (e.g., predictions for another split), and don't pass a file
path to it. To evaluate exactly one file, set `predictions_path` instead; it also accepts a glob pattern.

The output JSON file from MEDS-Evaluation will contain the results of the evaluation, including the AUROC,
which is the primary metric for MEDS-DEV at this time.

### Re-running commands and `do_overwrite`

`meds-dev-dataset`, `meds-dev-task`, `meds-dev-model`, and `meds-dev-evaluation` are all safe to re-run:

- When a command succeeds, it writes an empty `.done` file to its `output_dir`. A later run with the same
    `output_dir` sees that file and skips the work, _even if you changed other arguments_. `meds-dev-model`
    tracks this per step (in each step's directory), so a re-run resumes at the first step that has not
    finished.
- If an earlier run did not finish, `meds-dev-dataset` and `meds-dev-model` refuse to run a different
    command than the one saved in `cmd.sh` (in `output_dir`, or in the step's directory for
    `meds-dev-model`), so outputs from two configurations never get mixed.
- For `meds-dev-dataset`, `meds-dev-task` and `meds-dev-evaluation`, `do_overwrite=True` deletes everything
    in `output_dir` before running, so the command starts from scratch. The `.logs` directory, which holds
    the current run's logs, is kept. `meds-dev-dataset` never deletes `raw_input_dir`.
- For `meds-dev-model`, `do_overwrite=True` means `overwrite=all`: it clears the directories of the steps
    that run, and nothing else in `output_dir`. See [Overwriting](#overwriting).

### Adding your result to MEDS-DEV

Package each evaluation with `meds-dev-pack-result`, then submit the packed files with `meds-dev-submit`:

```bash
meds-dev-pack-result evaluation_fp=$EVALUATION_DIR/results.json result_fp=$RESULTS_DIR/$TASK_NAME/result.json \
	dataset=$DATASET_NAME task=$TASK_NAME model=$MODEL_NAME

meds-dev-submit $RESULTS_DIR       # prints what it would do; opens nothing
meds-dev-submit $RESULTS_DIR --yes # opens the result-submission issues
meds-dev-submit $RESULTS_DIR --reason hardware --notes "Rerun on 1x H100 (bf16)." --yes
```

`meds-dev-submit` takes result files, or folders it searches for them, and:

1. validates every result as the submission workflow will (and checks that each task supports its dataset);
    if any is invalid, nothing is submitted;
2. opens the [result-submission issues](.github/ISSUE_TEMPLATE/benchmark-result.yml) that record them: one
    issue per model, with up to 100 results (`--one-issue-per-result` for one each). A result that already has
    an issue is skipped (`--force` submits it again);
3. if a result's model is not in MEDS-DEV yet, opens the pull request that adds it instead (see
    [Adding a model](#adding-a-model)), and leaves that model's results for later: run the command again once
    the pull request is merged.

`--reason` (`new`, `reproduction`, `hardware` or `correction`) and `--notes` (public, at most 280 characters,
e.g. the hardware it ran on) are written into each result's optional `submission` block and into the issue.

It drives GitHub through the [`gh` command line tool](https://cli.github.com), logged in as you
(`gh auth login`). Without `gh` (or not logged in), it still validates everything, then prints links instead
of opening anything: one GitHub issue form per result, already filled in, and, for a model MEDS-DEV does not
have yet, the steps and the link to open its pull request by hand. Check the open submissions first: without
`gh` it cannot tell which results were already submitted. Without `--yes`, it only prints what it would open. If GitHub does not let you label the
issues (only maintainers may, through its API), the command asks a maintainer, in a comment, to add the
`result-submission` label: the results are recorded once it is on. You can also open the issue form by hand
and paste a result's JSON into it.

If you successfully run the sequence of stages above on a new dataset not yet included in MEDS-DEV -- let us
know and we'll happily help you add your dataset's information (but no sensitive data) and these results to
the public record to help advance the science of Health AI!

For an overview of how submissions, datasets, tasks, and models flow from this repository to the
[MEDS website](https://medical-event-data-standard.github.io) leaderboard — and how to debug or manually
trigger the pipeline — see [`src/MEDS_DEV/web/README.md`](src/MEDS_DEV/web/README.md).

## Contributing New Things to MEDS-DEV

> [!NOTE]
> See the [templates](templates) folder for templates for the README files for new tasks, datasets, or models!

### Adding a dataset

To add a dataset, you will need to create a new directory under `src/MEDS_DEV/datasets/` with the name of the
dataset, containing the following files:

1. `README.md`: This file should contain a description of the dataset. See the [templates](templates) for examples.
2. `requirements.txt`: This file should be a valid `pip` specification for what is needed to install the ETL
    to build the environment. _The ETL must be runnable on Python 3.11_.
3. `dataset.yaml`: This file needs to have two keys: `metadata` and `commands`. Under `commands`, you must
    have `build_full` and may provide `build_demo`. These commands, when run with their requirements installed,
    with the specified placeholder variables (indicated in python syntax, include `temp_dir` for intermediate
    files, `raw_input_dir` for the raw source data, and `output_dir` for where you want the final MEDS cohort
    to live) will produce the desired MEDS cohort. The `metadata` key should contain information about the dataset. See the `MIMIC-IV` dataset for an
    example of the allowed syntax here. Mandatory keys include `description`, `access_policy`, and the key
    `contacts` with at least one entry. Note that the values for `access_policy` are restricted to the values
    of the `AccessPolicy` `StrEnum` in the `MEDS_DEV.datasets` codebase, namely:
    - `"public_with_approval"`: Data that can be used (in principle) by anyone, but requires approval to access.
    - `"public_unrestricted"`: Data that can be used by anyone with no restrictions or gating.
    - `"institutional"`: Data that is only available within a specific institution or department, but is in
        principle accessible to all researchers within that group. This should not be used for data that has
        only been approved for a single group or a single research process.
    - `"private_single_use"`: Data that is only available to a single research group or project, and is not
        available nor likely to ever become available outside of that limited context.
    - `"other"`: Any other access mode that does not fit into the above categories. If you use this, you must
        describe the access policy in more details in the `access_details` optional field in the metadata.
4. `predicates.yaml` contains ACES syntax predicates to realize the target tasks.
5. Optionally, you should add a `refs.bib` file with a BibTex entry users should cite when they use the
    dataset.

If all of these are defined, then you can, after installing `MEDS-DEV` via `pip install -e .`, run the command
`meds-dev-dataset dataset=DATASET_NAME output_dir=OUTPUT_DIR` to generate the MEDS cohort for that dataset
(with `demo=True` if you want the demo version).

### Adding a task

To add a task, simply create a new task configuration file under `src/MEDS_DEV/tasks` with the desired
(slash-separated) task name. The task configuration file should be a valid ACES configuration file, with the
predicates left as placeholders to-be-overwritten by dataset-specific predicates. In addition, in the same
series of folders leading to the task configuration file, you should have `README.md` files that describe what
those "categories" of tasks mean. Note you can also specify a `refs.bib` file here, like with a dataset.

Once a task is defined, then you can, after installing `MEDS-DEV` via `pip install -e .`, run the command
`meds-dev-task task=TASK_NAME dataset=DATASET_NAME output_dir=OUTPUT_DIR dataset_dir=DATASET_DIR` to generate
the labels for task `TASK_NAME` over dataset `DATASET_NAME` stored in the directory `DATASET_DIR` in the
output directory `OUTPUT_DIR`.

You should also specify meaningful metadata about the task in the `metadata` key of the task configuration.
This metadata should include a list of datasets that the task is applicable to, e.g.,

```yaml
metadata:
  description: >-
    A description of your task
  contacts:
    - name: Your name
      github_username: Your GitHub username
  supported_datasets:
    - MIMIC-IV
    - '...'
```

The datasets you highlight in the `supported_datasets` key will also be used to test this task config against
the supported MEDS-DEV datasets.

### Adding a model

> [!TIP]
> The recommended way to create a new model is the
> [MEDS algorithm template](https://github.com/McDermottHealthAI/MEDS_algorithm_template)
> ([documentation](https://meds-algorithm.readthedocs.io/en/latest/)). It generates a repository with a
> standard command-line interface for six profiles (`supervised`, `finetune`, `probe`, `zero_shot_direct`,
> `zero_shot_materialized`, `predict_only`), conformance tests that run the model through MEDS-DEV, and one
> `model.yaml` per profile. Register a profile with:
>
> ```bash
> meds-algorithm-add-to-meds-dev --meds-dev /path/to/MEDS-DEV --name my_model --profile probe
> ```
>
> which adds it as the `my_model__probe` model. If the generated `model.yaml` still has a `commands` block,
> convert it with the [migration table](#migrating-a-modelyaml-with-a-commands-block) below. The template
> is optional, but MEDS-DEV uses its profiles and step names: any `model.yaml` that follows the structure
> described here can be added.

To add a model, create a new subdirectory of `src/MEDS_DEV/models/` with the name of the model. Then, within
this subdirectory, create a `requirements.txt`, `README.md`, and `model.yaml` file. The `requirements.txt`
contains the necessary Python packages to install to run the model, similar to dataset creation, the
`README.md` contains a description of the model, and the `model.yaml` file contains some programmatic
information about the model: a `metadata` key (see the existing models for examples), and most critically
the `steps` needed to train the model from scratch on a MEDS dataset and predict with it. Note you can also
specify a `refs.bib` file here, like with a dataset.

A `model.yaml` has exactly one profile. A model that supports several approaches (e.g. trained from scratch,
fine-tuned, probed, zero-shot) gets one subfolder per approach, each with its own `model.yaml`,
`requirements.txt` and `README.md`, and the model's folder keeps a `README.md` comparing them. Each subfolder is
a model in its own right, named by its path: `eic_ar/sup`, `eic_ar/ft`, `eic_ar/lp` and `eic_ar/zs` are four
models, benchmarked and ranked separately. See [`eic_ar`](src/MEDS_DEV/models/eic_ar) and
[`motor`](src/MEDS_DEV/models/motor).

#### `model.yaml`

A `model.yaml` names the model's `profile` and gives one shell command per step of that profile:

```yaml
metadata:
  display_name: My Model (fine-tuned)
  description: My model.
  contacts:
    - name: Jane Doe
profile: finetune
steps:
  preprocess_data: m preprocess {dataset_dir} {predicates_path} {step_dir}
  pretrain: m pretrain {preprocess_data_dir} {step_dir}
  train_finetune: m finetune {pretrain_dir} {labels_dir} {step_dir}
  predict_finetune: m predict {train_finetune_dir} {split} {step_dir}
```

(`m` stands for the model's own command-line tool.) `metadata` holds a `description`, at least one entry in
`contacts`, and optionally `links` and a `display_name`. The `display_name` is the name readers see, e.g. on the
MEDS-DEV website, instead of the model's key (its directory under `src/MEDS_DEV/models/`, e.g. `meds_tab/large`),
which commands and results keep using. Write the model's name as its authors do, with the variant in
parentheses, e.g. `MEDS-Tab (large)`.

The profiles and their steps are those of the
[`meds-algorithm`](https://meds-algorithm.readthedocs.io/en/latest/) package, which the MEDS algorithm
template builds on:

| `profile`                | Steps, in order                                                                       | Use when                                                          |
| ------------------------ | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| `supervised`             | `preprocess_data`, `train_supervised`, `predict_supervised`                           | learning a task-specific model directly from the training labels  |
| `finetune`               | `preprocess_data`, `pretrain`, `train_finetune`, `predict_finetune`                   | updating a pre-trained encoder together with a task-specific head |
| `probe`                  | `preprocess_data`, `pretrain`, `infer_embeddings`, `train_probe`, `predict_probe`     | fitting a task-specific head on frozen representations            |
| `zero_shot_direct`       | `preprocess_data`, `pretrain`, `predict_zero_shot_direct`                             | predicting a task from its definition, without labels             |
| `zero_shot_materialized` | `preprocess_data`, `pretrain`, `infer_trajectories`, `predict_zero_shot_materialized` | generating futures, then evaluating the task's definition on them |
| `predict_only`           | `preprocess_data`, `predict_only`                                                     | applying a fixed model or an in-context learner, without training |

MEDS-DEV checks a `model.yaml` against its profile when it loads the model:

- Every step must be one of the profile's steps, and every step of the profile must be given. The only
    exception is `preprocess_data`, which a model without task-independent preprocessing may leave out.
- Steps run in the profile's order. `preprocess_data` and `pretrain` are task-independent: they receive no
    labels, run once per dataset and are shared by every task. The other steps run once per task.
- The last step is the predict step. It must store its predictions as a set of parquet files in its
    `{step_dir}`, in the format expected by `meds-eval`.
- For the zero-shot profiles, the predict step must use `{task_criteria_path}`.

The model's environment is built with the interpreter MEDS-DEV runs on. If the model's requirements need
another Python version, set the optional `python` key (e.g., `python: "3.12"`): the environment is then built
with that version, which `uv` downloads when it is not installed.

Commands run with the model's requirements installed, and can use these template variables:

| Template variable      | Available in      | Value                                                                                   |
| ---------------------- | ----------------- | --------------------------------------------------------------------------------------- |
| `{dataset_dir}`        | every step        | the MEDS dataset                                                                        |
| `{model_dir}`          | every step        | the model's directory in MEDS-DEV (for its scripts and configuration files)             |
| `{demo}`               | every step        | whether this is a demo run (`True` or `False`)                                          |
| `{predicates_path}`    | every step        | the dataset's predicates file, from the `predicates_path` argument (e.g., to featurize) |
| `{model_config}`       | every step        | the `model_config` argument (a file of the model's own settings), or an empty string    |
| `{step_dir}`           | every step        | this step's output directory                                                            |
| `{<step>_dir}`         | every later step  | the output directory of an earlier step, e.g. `{pretrain_dir}`                          |
| `{labels_dir}`         | task-scoped steps | the task's labels                                                                       |
| `{task_criteria_path}` | task-scoped steps | the task's ACES criteria file, for models that predict a task from its definition       |
| `{split}`              | the predict step  | the split to predict (default: `held_out`)                                              |

A step _needs_ the earlier steps whose `{<step>_dir}` its command uses: they are run first (or reused if
they already finished), and nothing else has to be declared. `{task_criteria_path}` is the
`task_criteria_path` argument or, by default, the registered criteria file of the task. See
[Using a model](#using-a-model) for where steps are stored and how they are run, and the help string of
`meds-dev-model` for more information. The existing models are examples: `random_predictor`
(`predict_only`), `meds_tab/large` and `genhpf` (`supervised`), `cehrbert` (`finetune`), and `everyquery`
(`zero_shot_direct`), and `curiosity/small` (`zero_shot_materialized`).

#### Opening the pull request with `meds-dev-submit`

`meds-dev-submit` can open the pull request for you: give it the model's folder (with `model.yaml`,
`README.md` and `requirements.txt`) as `--model-dir`, or register the model in your checkout of MEDS-DEV first
(a model made with [`meds-algorithm`](https://github.com/McDermottHealthAI/meds-algorithm) is registered with
`meds-algorithm-add-to-meds-dev`). With results, they wait for the model; without, only the pull request is
opened, so the model can be reviewed before you run it at scale:

```bash
meds-dev-submit --model-dir path/to/my_model --yes              # only the pull request (named after the folder)
meds-dev-submit --model-dir path/to/x --model my/model --yes    # ... under another MEDS-DEV name
meds-dev-submit $RESULTS_DIR --model-dir path/to/my_model       # with results: checks everything; prints the plan
meds-dev-submit $RESULTS_DIR --model-dir path/to/my_model --yes # forks MEDS-DEV and opens the pull request
```

It checks the folder (the required files, `model.yaml` against its profile, and no file over 1 MB: weights
belong on PyPI or the Hugging Face Hub, not here), forks MEDS-DEV to your account, pushes a branch
`add-model/<name>` that adds the folder under `src/MEDS_DEV/models/<name>/`, and opens a pull request against
`dev` that lists the results waiting for it. If an open pull request already adds the model, it is reused.
Results are submitted once the model is merged, as the workflow that records them rejects unknown models: run
the same command again then. A model's code (and any weights it downloads) must be public, so others can
reproduce its results.

#### Migrating a `model.yaml` with a `commands` block

Earlier `model.yaml` files had a `commands` block with four slots (`unsupervised`/`supervised` x
`train`/`predict`). They are no longer supported, and MEDS-DEV fails to load a model that still uses one. To
migrate:

| `commands` block              | Now                                                                    |
| ----------------------------- | ---------------------------------------------------------------------- |
| (none)                        | `profile`: the profile whose steps the model has                       |
| `commands.unsupervised.train` | `preprocess_data` and `pretrain`                                       |
| `commands.supervised.train`   | the profile's training steps, e.g. `train_finetune`                    |
| `commands.supervised.predict` | the profile's predict step, e.g. `predict_finetune`                    |
| a slot set to `null`          | no step                                                                |
| `{output_dir}`                | `{step_dir}`                                                           |
| `{model_initialization_dir}`  | `{<step>_dir}` of the step whose output is read, e.g. `{pretrain_dir}` |

Previously, the single `model_initialization_dir` argument chained each stage to the previous one; now a
step can read any number of earlier outputs. `meds-dev-model` no longer takes `dataset_type` and `mode`:
it runs every step by default, and `steps` selects some of them. The predictions of a run are now under
`<output_dir>/<dataset_name>/<task_name>/predict/`.

## Quick Local Check of a Model, Dataset, or Task

> [!NOTE]
> On pull requests, CI runs the code-quality and fast checks only. The integration tests (building
> datasets, extracting tasks, training models) run only when a maintainer adds the `integration` label
> (#396), and after merging, on the push to `dev`. Please check your dataset, task or model locally with
> this script before asking for that label.

`scripts/smoke_test.py` checks that a model, dataset, or task works end to end. It runs
`meds-dev-dataset`, then `meds-dev-task`, `meds-dev-model` and `meds-dev-evaluation`, but only as much of
that chain as your arguments need. By default it builds a demo dataset (MIMIC-IV or eICU). With
`--dataset_dir` it uses any MEDS dataset you already have on disk instead:

```bash
python scripts/smoke_test.py                                                   # MIMIC-IV demo, mortality/in_icu/first_24h, random_predictor
python scripts/smoke_test.py --model meds_tab/large --task readmission/icu/30d # a model on a task
python scripts/smoke_test.py --dataset eICU --task readmission/icu/30d         # a task (dataset + labels)
python scripts/smoke_test.py --dataset eICU                                    # a dataset (its demo build)
python scripts/smoke_test.py --dataset MIMIC-IV --dataset_dir /path/to/MEDS --model random_predictor
```

For a dataset that is not registered in MEDS-DEV, also pass `--predicates_path`. The outputs go to
`./smoke_test` (`--work_dir`) and finished steps are reused, so reruns are quick. Use `--overwrite` to redo
them and `--dry_run` to only print the commands. Run `python scripts/smoke_test.py --help` for all options.

## Efficient Testing

To make testing more efficient during model / task development, you can use a local, persistent cache dir to
avoid repeating the parts of the test setup you aren't changing. To do this, use the following command line
arguments with pytest:

```bash
pytest --doctest-modules -s --persistent_cache_dir=$TEST_CACHE --cache_dataset='all' --cache_task='all'
```

Note that

1. The `--persistent_cache_dir` argument specifies the directory where the cache will be stored. It must be an
    existing directory on disk.
2. You can either specify `--cache_dataset`, `--cache_task`, and/or `--cache_model` with a list of specific
    datasets, models, or tasks to cache by using the argument multiple times with the specific names, or you
    can use `'all'` to cache all datasets, models, or tasks, as is shown above.
3. The cached parts specified via the arguments will be stored in the persistent cache directory; other parts
    will be stored in temporary directories and deleted in between runs. Persistently cached parts will not be
    re-run, even if the associated code for that part is changed. So, you need to manually ensure that you are
    only caching things that won't change with your code.

You can also restrict the set of tasks, datasets, and models that you explore using the command line options
`--test_task`, `--test_dataset`, and `--test_model`, respectively. These options can be used to run only the
selected options (repeating the argument as needed, e.g., `--test_task=task1 --test_task=task2`). If they are
omitted or if `'all'` is specified as an option, then all allowed tests will be run.

Note that _caching does not imply that test code will not be re-run_ -- instead, it just ensures that output
files are stored on disk in the specified directory. For some aspects of MEDS-DEV, this means that test-code
will be re-run and files replaced; for others, it will be reused. This is a feature, not a bug, as it allows
you to inspect output files while reliably re-testing code. However, if you want to fully reuse a component
of a test, you can also specify the additional arguments: `--reuse_cached_dataset`, `--reuse_cached_task`, or
`--reuse_cached_model` with the same syntax of the `--cache_*` and `--test_*` arguments. Then, the test code
will explicitly mark the specified components within the persistent cache directory as "reusable" and will
not re-run the associated MEDS-DEV code pipelines in between test runs, but simply reuse the outputs.

By default, even when caching is enabled, the testing code will clear the virtual environments of the various
model and dataset runs after they are no longer needed, to reduce the overall disk footprint of the test
suite. You can disable this by adding the argument `--no_do_clear_venvs` to the pytest command line.

## Notes

1. Some models in this repo use Hugging Face Datasets objects. These cache data to disk in a directory you
    can control via the environment variable `HF_DATASETS_CACHE`. If you have disk space or security concerns
    about storage in the ordinary cache directory, you should set this variable manually to a desired
    directory in your terminal before running MEDS-DEV commands. See #144 for more details.
