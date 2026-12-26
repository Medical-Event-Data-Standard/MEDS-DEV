# CLAUDE.md — MEDS-DEV

## What This Repo Is

MEDS-DEV (Medical Event Data Standard — Decentralized Extensible Validation) is a **benchmark
orchestration system**, not a model training framework. It stores YAML configuration files, task
definitions, training recipes, evaluation pipelines, and results — not runnable ML model code.
Models, datasets, and evaluation tools live in external packages; MEDS-DEV wraps them via CLI
entry points that create virtual environments, run commands, and collect outputs.

The core abstractions are:

- **Datasets** (`src/MEDS_DEV/datasets/`): Each has a `dataset.yaml` (ETL commands),
    `predicates.yaml` (ACES predicates), and `requirements.txt`.
- **Tasks** (`src/MEDS_DEV/tasks/`): ACES task configuration YAML files defining cohort
    extraction criteria. Tasks reference predicates that are overridden per-dataset.
- **Models** (`src/MEDS_DEV/models/`): Each has a `model.yaml` (train/predict shell commands
    with template variables), `requirements.txt`, and optional Python scripts.
- **Results** (`src/MEDS_DEV/results/`): JSON result packaging and validation.
- **Cohort stats** (`cohort_stats/<dataset>/<dataset_version>/<task>.json`): privacy-protected aggregates of
    task cohorts, used to track task changes and to check result submissions (`cohort_stats/README.md`).

## Build & Install

```bash
# Standard install (users reproducing benchmarks)
pip install MEDS-DEV

# Development install (contributors): editable install plus the `dev` dependency group
uv sync
```

Supports Python 3.11–3.13 (fast checks run on all three; integration tests and dataset/model venvs use 3.11).
Python 3.14 is blocked on `hydra-core` 1.3, whose CLIs crash on 3.14. The version is static in
`pyproject.toml`: release with `uv version --bump minor|patch|major` and merge into `main`, which
publishes to PyPI and tags the release (see `CONTRIBUTORS.md`).

## Running Tests

Tests are split into two tiers using pytest markers:

- **Fast tests** (`-m "not integration"`): doctests, registry validation, unit tests, CLI error
    tests. No venvs, no dataset builds. Target: under 5 minutes.
- **Integration tests** (`-m integration`): end-to-end tests that build datasets, extract tasks,
    create model venvs, train/predict, evaluate, and package results.

```bash
# Fast checks only (doctests + unit + registry validation)
pytest --doctest-modules -m "not integration" -x

# Full integration suite (builds demo datasets, creates model venvs, runs end-to-end)
pytest -v -s -x --doctest-modules

# One dataset lane (integration tests scoped to a single dataset)
pytest -v -s -x -m integration --test_dataset=MIMIC-IV_DEMO

# One task lane
pytest -v -s -x -m integration --test_task=mortality/in_icu/first_24h

# One model lane
pytest -v -s -x -m integration --test_model=random_predictor

# Full suite with persistent caching (much faster on repeat local runs)
mkdir -p /tmp/meds_dev_cache
pytest -v -s -x --doctest-modules \
	--persistent_cache_dir=/tmp/meds_dev_cache \
	--cache_dataset=all --cache_task=all --cache_model=all \
	--reuse_cached_dataset=all

# Test a single model only
pytest -v -s -x --test_model=random_predictor

# Test a single task only
pytest -v -s -x --test_task=mortality/in_icu/first_24h
```

**Key test options:**

- `--persistent_cache_dir=DIR` — persist built datasets/models across runs (DIR must exist)
- `--download_cache_dir=DIR` — keep demo datasets' raw downloads in `DIR/<dataset>/raw` across builds
    (passed as `raw_input_dir`); the ETL still always runs (full-integration CI caches only these downloads)
- `--cache_dataset=NAME|all` — cache dataset builds in persistent dir
- `--cache_task=NAME|all` — cache task extractions
- `--cache_model=NAME|all` — cache model outputs
- `--reuse_cached_dataset=NAME|all` — skip re-running dataset builds if cached
- `--test_dataset=NAME|all`, `--test_task=NAME|all`, `--test_model=NAME|all` — filter which
    components to test

Tests are **ordered** by `pytest_collection_modifyitems` in conftest.py to ensure datasets are
built before tasks, and tasks before models. Tests within a model are grouped so venvs can be
cleaned up between models.

### CI Tiers

CI uses a tiered, change-aware strategy (see `.github/workflows/tests.yaml`):

1. **Fast checks** — always run (lint + doctests + unit/registry tests)
2. **Affected integration lanes** — run only for changed datasets, tasks, or models. **On PRs they are
    opt-in (#396):** they run only with the `integration` label; without it, `determine-scope` reports what
    the label would run but schedules no lanes. After a merge, the push to `dev` runs the lanes that merge
    affects, so nobody waits on them but regressions still show up on `dev` before a release
3. **Full integration** — runs on the weekly schedule, manual dispatch, the `full-ci` PR label, or
    when shared/core files change (on PRs, only with the `integration` label; always on pushes to `dev`). It runs as one parallel job
    per model × dataset × task that pytest collects (so new components are picked up automatically). A
    `full-integration-setup` job lists them and caches the raw demo downloads, and a `demo-datasets` job
    builds each demo dataset once per run and hands it to the combination jobs as an artifact

Pushes to `main` run only the fast checks: what they bring was tested on `dev`, and the full regression (which
also publishes `_web/ci/latest.json`) runs weekly; dispatch *Tests* with scope `full` to run it sooner. The
integration matrices run at most 6 jobs at once (`max-parallel`), because the organization has 20 runners in
total and the `_web` regeneration and other short jobs must not wait hours behind them.

To run a PR's affected integration lanes, add the `integration` label; to force a full CI run, add the
`full-ci` label. A new push or label on a PR, or a new push to `main`, cancels the earlier test run. Before asking for the label,
reproduce a lane locally with `scripts/smoke_test.py` (end-to-end, on a demo or local dataset).

The summary job `run_tests_ubuntu` and the `code-quality` job are required status checks on `main` and `dev`
(the "Require PRs for Main/Dev" ruleset), so `tests.yaml` must keep running on every PR: turning it off
blocks all merges.

## Code Quality

```bash
# Pre-commit runs the configured linters/formatters
pre-commit run --all-files
```

## Architecture

### Entry Points (CLI commands)

Defined in `pyproject.toml` under `[project.scripts]`:

- `meds-dev-dataset` → `MEDS_DEV.datasets.__main__:main`
- `meds-dev-task` → `MEDS_DEV.tasks.__main__:main`
- `meds-dev-expand-task-templates` → `MEDS_DEV.tasks.templates:main` (argparse: writes the tasks of the templates
    as files)
- `meds-dev-model` → `MEDS_DEV.models.__main__:main`
- `meds-dev-evaluation` → `MEDS_DEV.evaluation.__main__:main`
- `meds-dev-pack-result` → `MEDS_DEV.results.__main__:pack_result`
- `meds-dev-validate-result` → `MEDS_DEV.results.__main__:validate_result`
- `meds-dev-submit` → `MEDS_DEV.results.submit:main` (argparse, not Hydra: validates packed results, opens
    the result-submission issues and, for a model not in MEDS-DEV yet, its pull request, through `gh`)

The benchmark entry points use **Hydra** for configuration. Configs live in `src/MEDS_DEV/configs/` as
YAML files prefixed with `_`. Arguments are passed as Hydra overrides (dot-list syntax).

### Virtual Environment Isolation

Models and datasets run in isolated venvs to avoid dependency conflicts. The venv lifecycle is
managed by `src/MEDS_DEV/utils.py`:

- `install_venv(venv_dir, requirements)` — creates a venv and installs requirements with `uv`
- `temp_env(cfg, requirements)` — context manager that sets up venv + PATH
- `run_in_env(cmd, output_dir, env)` — runs a shell command in the venv, writes a `.done`
    sentinel on success to support idempotent reruns

### Registry Dictionaries

On import, `MEDS_DEV.__init__` populates three module-level dicts by scanning package resources:

- `DATASETS` — keyed by slash-separated path from `datasets/` dir (e.g., `"MIMIC-IV"`)
- `TASKS` — keyed by slash-separated path from `tasks/` dir (e.g., `"mortality/in_icu/first_24h"`)
- `MODELS` — keyed by slash-separated path from `models/` dir (e.g., `"meds_tab/large"`)

These are populated at import time via `importlib.resources.files()` + `rglob()`. A task folder with a
`template.yml` and a `table.yml` adds one task per row that has `supported_datasets`
(`MEDS_DEV/tasks/templates.py`; the expanded files are in the user's cache). `TASKS[name]["collection"]` is
that folder, or `None`; the integration tests run a sample of each collection.

### Test Fixtures (tests/conftest.py)

The test suite uses **session-scoped parametrized fixtures** that chain together:

```
demo_dataset (builds MEDS data via meds-dev-dataset)
    → task_labels (extracts labels via meds-dev-task)
        → unsupervised_model (the model's dataset-scoped steps, if any, via meds-dev-model)
            → supervised_model (the task-scoped steps, incl. predict, via meds-dev-model)
                → evaluated_model (evaluate via meds-dev-evaluation)
                    → packaged_result (pack via meds-dev-pack-result)
```

`pytest_generate_tests` dynamically parametrizes based on which tasks support which datasets
(via the `supported_datasets` field in task metadata). The cross-product of datasets × tasks ×
models is filtered by compatibility.

## Conventions

### Code Style

- Python 3.11+ features are expected (match statements, type unions with `|`, etc.)
- Type hints on all function signatures
- Google-style docstrings with `>>>` doctests for all public functions
- Doctests are run as part of the test suite (`--doctest-modules` in pytest config)
- Use `polars` (not pandas) for DataFrame operations
- Use `Path` objects (not strings) for filesystem paths
- Use `OmegaConf` for YAML config loading, `DictConfig` for typed config access

### Adding a New Dataset

1. Create `src/MEDS_DEV/datasets/<name>/` with: `dataset.yaml`, `predicates.yaml`,
    `requirements.txt`, `README.md`
2. `dataset.yaml` must have `metadata` (with `description`, `contacts`, `access_policy`) and
    `commands` (with `build_full` and `build_demo` using `{temp_dir}`, `{raw_input_dir}`, and `{output_dir}`
    placeholders)
3. `predicates.yaml` contains ACES-syntax predicates for task extraction
4. Access policy must be one of: `public_with_approval`, `public_unrestricted`, `institutional`,
    `private_single_use`, `other`

### Adding a New Task

1. Create a YAML file under `src/MEDS_DEV/tasks/<category>/<subcategory>/<name>.yaml`
2. Must be a valid ACES configuration file with predicates left as `???` placeholders
3. Include `metadata.supported_datasets` listing compatible dataset names
4. Add README.md files in parent directories describing the task category

### Adding a New Model

1. Create `src/MEDS_DEV/models/<name>/` with: `model.yaml`, `requirements.txt`, `README.md`
2. `model.yaml` must have `metadata`, a `profile` and `steps`: one shell command per step of the
    profile. Profiles and step names are those of the `meds-algorithm` package (`PROFILE_STEPS` in
    `src/MEDS_DEV/models/steps.py`), e.g. `finetune`: `preprocess_data`, `pretrain`,
    `train_finetune`, `predict_finetune`. Every step of the profile is required except
    `preprocess_data`. `preprocess_data` and `pretrain` are task-independent (run once per dataset and
    shared by every task); the other steps run per task, and the last one is the predict step.
    `metadata.display_name` (optional; validated by the shared `Metadata` in `utils.py`) is the name
    shown instead of the key, e.g. on the website: `MEDS-Tab (large)` for `meds_tab/large`
3. Commands use template variables: `{dataset_dir}`, `{model_dir}`, `{demo}`, `{step_dir}` (the
    step's output directory), `{<step>_dir}` (the output of an earlier step; using it makes the step
    need that step), and (optionally) `{predicates_path}` for models that need a predicates file
    (populated from the `predicates_path` argument to `meds-dev-model`). Task-scoped steps can also
    use `{labels_dir}` and `{task_criteria_path}` (the task's ACES criteria file: the
    `task_criteria_path` argument, else the registered file of the task); the predict step can use
    `{split}`
4. The predict step must write parquet files compatible with `meds-eval` to its `{step_dir}`
    (or a subdirectory of it). An optional `python` key (e.g., `python: "3.12"`) sets the Python
    version of the model's environment, when its requirements do not support MEDS-DEV's interpreter
5. The recommended way to create a new model is the
    [MEDS algorithm template](https://github.com/McDermottHealthAI/MEDS_algorithm_template), which
    registers each profile as `<name>__<profile>` via `meds-algorithm-add-to-meds-dev`
6. Parsing, validation, planning and execution of steps live in `src/MEDS_DEV/models/steps.py`.
    Steps are stored under `<output_dir>/<dataset_name>/_shared/<step>/` (dataset-scoped) and
    `<output_dir>/<dataset_name>/<task_name>/<step>/` (task-scoped; the predict step under
    `.../predict/`). `meds-dev-model` runs every step by default; `steps=[...]` selects some.
    The earlier `commands` block (`unsupervised`/`supervised` → `train`/`predict` slots) is no
    longer supported and fails when the registry loads. See the README section "Adding a model"

### YAML Config Conventions

- Task configs: predicates that vary per-dataset use `???` (Hydra missing marker)
- Dataset predicates: use `code: { regex: "^PATTERN//.*" }` syntax
- Model step commands: use `|-` for multi-line shell scripts, `>-` for single commands

## Key Dependencies

| Package            | Purpose                                |
| ------------------ | -------------------------------------- |
| `meds==0.4.1`      | MEDS data schema and split constants   |
| `es-aces==0.8.2`   | ACES task extraction engine            |
| `hydra-core`       | CLI configuration management           |
| `meds-eval==0.1.1` | Prediction evaluation (AUROC, etc.)    |
| `validators`       | Email/URL validation for metadata      |
| `polars`           | DataFrame operations in tests          |
| `omegaconf`        | YAML config loading (comes with hydra) |

## Common Pitfalls

- **Don't run `pytest` without flags if you just want fast feedback.** The full suite builds
    datasets and model venvs. Use `--doctest-modules -m "not integration"` for quick iteration.
- **Model venvs can conflict with the host environment.** Models run in isolated venvs created
    by `utils.install_venv()`. Don't install model requirements into your dev environment.
- **Task `supported_datasets` is validated against the `DATASETS` registry at import time.**
    If you add a task referencing a dataset that doesn't exist yet, import will fail.
- **The `.done` sentinel file in `run_in_env` means commands are idempotent.** If a command
    succeeded before, it won't re-run. Delete the `.done` file (or pass `do_overwrite=True`) to
    force a re-run. For `meds-dev-model`, each step has its own `.done` file, and `do_overwrite=True`
    means `overwrite=all` (clear the steps that run); `overwrite=task` keeps shared steps.
- **`pytest_collection_modifyitems` reorders tests.** Test file numbering (test_0, test_1, etc.)
    is a hint, but the actual execution order is determined by the sort key in conftest.py.
- **Hydra changes the working directory by default.** Entry points using `@hydra.main` will
    `cd` into a Hydra output directory. Use absolute paths in test fixtures.
