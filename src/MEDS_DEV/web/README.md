# MEDS_DEV.web — website integration

This module owns the tooling that surfaces datasets, tasks, models, and benchmark results on the
[MEDS website](https://medical-event-data-standard.github.io), plus the count badges in the top-level
README. Five CLIs plus the supporting library:

- [`meds-dev-collate-entities`](collate_entities.py) — walk `src/MEDS_DEV/{datasets,tasks,models}/`
    and emit the JSON manifests the website consumes (`datasets.json`, `tasks.json`, `models.json`),
    plus `docs.json` with the repo's other markdown pages (this README among them).
- [`meds-dev-collate-api`](collate_api.py) — parse the `MEDS_DEV` package's docstrings statically with
    [griffe](https://mkdocstrings.github.io/griffe/) and emit `api.json`, the API reference the website
    renders. griffe comes with the `web` extra (`pip install "MEDS_DEV[web]"`; `uv sync` installs it for
    development).
- [`meds-dev-write-count-badges`](count_badges.py) — count the datasets, tasks, and models in the
    same tree and emit one [shields.io endpoint](https://shields.io/badges/endpoint-badge) badge file
    per count, which the README badges render.
- [`meds-dev-render-task-figures`](task_figures.py) — draw each task's timeline as SVG (auto, light and
    dark themes) and its windows and predicates tables as Markdown, with
    [Taskviz](https://github.com/rvandewater/Taskviz). Reads only the task YAMLs.
- [`meds-dev-aggregate-results`](aggregate_results.py) — read per-issue `result.json` blobs from
    the `_results` orphan branch and emit the aggregated `all_results.json` the website consumes.
- [`meds-dev-process-submission`](process_submission.py) — extract the fenced ```` ```json ````
    block from a GitHub issue body, validate it against `MEDS_DEV.results.Result`, and write the
    canonical (NaN-sanitized) JSON. Used by `upload_benchmark_result.yaml`.

This README is the runbook for the whole pipeline these CLIs are part of: it explains who fires
them, where their output goes, who reads it, and how to debug or manually trigger the chain. It's
the answer to "why isn't my new submission showing up" and "how do I refresh `_web` after a failed
auto-run".

## Architecture at a glance

```mermaid
flowchart LR
    %% Events / triggers
    IssueLabel([issue labeled<br/>result-submission]):::event
    PushMain([push to main<br/>package, docs or<br/>cohort stats changed]):::event
    Manual([manual<br/>workflow_dispatch]):::event

    %% Workflows
    Upload[upload_benchmark_result.yaml]:::workflow
    Aggregate[aggregate_benchmark_results.yaml]:::workflow
    Regen[regenerate_entities.yaml]:::workflow

    %% Storage (branches)
    Main[(main)]:::store
    Results[(_results)]:::store
    Web[(_web)]:::store

    %% Consumer
    Site[[MEDS website]]:::consumer

    %% Triggers: what fires a workflow (dashed)
    IssueLabel -.-> Upload
    PushMain -.-> Regen
    Manual -.-> Aggregate
    Upload -. workflow_call .-> Aggregate

    %% Data reads: branch -> workflow (solid)
    Results -- reads --> Aggregate
    Main -- reads --> Regen
    Web -- fetches at runtime --> Site

    %% Data writes: workflow -> branch (solid)
    Upload -- writes --> Results
    Aggregate -- writes --> Web
    Regen -- writes --> Web

    classDef event fill:#dbeafe,stroke:#3b82f6,color:#1e3a8a
    classDef workflow fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef store fill:#e5e7eb,stroke:#4b5563,color:#1f2937
    classDef consumer fill:#d1fae5,stroke:#059669,color:#064e3b
```

**How to read this.** Two kinds of arrows, each with its own meaning:

- **Dashed arrows** are **triggers**: what causes a workflow to start. Events (blue) on the left
    fire workflows (orange) in the middle. The `workflow_call` arrow from Upload to Aggregate is
    the same idea — Upload triggering Aggregate as part of its run.
- **Solid arrows** are **data flow**: which branches a workflow reads from and writes to. So
    `Results -- reads --> Aggregate` means Aggregate checks out `_results`; `Upload -- writes -->   Results` means Upload pushes a new `result.json` to `_results`. The website is a consumer at
    the far right — it fetches `_web` raw URLs at runtime, no build-time dependency.

Walking the submission path: a contributor labels an issue, which fires Upload. Upload writes the
`result.json` to `_results` and then triggers Aggregate via `workflow_call`. Aggregate reads the
full `_results` tree and writes `all_results.json` to `_web`. The website re-reads `_web` on the
next page load.

Walking the source-edit path: a maintainer pushes a change to the package or its markdown pages to
`main`. That fires Regen, which reads the source tree from `main` and writes refreshed
`entities/*.json` (entity manifests, docs pages and API reference), `badges/*.json` and
`task_figures/` to `_web`. Independent of the submission flow.

The Upload → Aggregate chain uses `workflow_call` rather than a `push: branches: [_results]`
trigger on the aggregator because GitHub's `GITHUB_TOKEN` is documented not to fire downstream
workflows on its pushes. `workflow_call` + a job-level `needs:` is the explicit chain that
side-steps this and keeps the run ordered.

## The two orphan branches

These branches share a name with the repo but no shared history with `main`. They're storage, not
code. Don't merge them, don't rebase, don't fast-forward — only the workflows below should write
to them.

### `_results`

Per-issue raw result blobs. Layout:

```
_results/
├── 197/
│   └── result.json
├── 199/
│   └── result.json
└── ...
```

A batch submission (an issue whose `json` block is a list of results, at most 100) is stored as
`_results/<issue>/<k>/result.json`, one per entry in list order, and aggregated under the keys
`"<issue>/<k>"`. The website keeps the newest result per (dataset, task, model), whatever the key.

Each `result.json` matches the schema in [`MEDS_DEV.results.Result`](../results/__init__.py)
— `dataset`, `task`, `model`, `timestamp`, `result`, `version`. The top-level directory name is the
GitHub issue number that submitted it.

### `_web`

Aggregated artifacts the website fetches at runtime. Layout:

```
_web/
├── badges/
│   ├── datasets.json
│   ├── tasks.json
│   └── models.json
├── entities/
│   ├── api.json
│   ├── datasets.json
│   ├── docs.json
│   ├── tasks.json
│   └── models.json
├── task_figures/
│   ├── index.json
│   └── mortality/in_icu/first_24h/
│       ├── figure.svg          # follows the reader's light/dark setting
│       ├── figure-light.svg
│       ├── figure-dark.svg
│       ├── windows.md
│       └── predicates.md
└── results/
    └── all_results.json
```

- **`entities/docs.json`** — auto-generated by [`collate_entities`](collate_entities.py): the markdown
    pages that are not entity READMEs, verbatim (the website rewrites their links).
- **`entities/api.json`** — auto-generated by [`collate_api`](collate_api.py): the API reference of the
    `MEDS_DEV` package, parsed from its docstrings.
- **`entities/{datasets,tasks,models}.json`** — auto-generated by [`collate_entities`](collate_entities.py) walking
    `src/MEDS_DEV/{datasets,tasks,models}/`. Schema mirrors the website's
    [`parse_tree.ts`](https://github.com/Medical-Event-Data-Standard/medical-event-data-standard.github.io/blob/main/src/lib/MEDS-DEV/parse_tree.ts) /
    [`types.ts`](https://github.com/Medical-Event-Data-Standard/medical-event-data-standard.github.io/blob/main/src/lib/MEDS-DEV/types.ts).
    A task with hosted [cohort stats](../../../cohort_stats/README.md) lists them in `tasks.json` under
    `data.cohort_stats`: one entry per file with its `dataset`, `dataset_version`, repo-relative `path`,
    headline `counts` and freshness `status` (`fresh`, `stale` or `no_digest`, as `check_MEDS_cohort_stats`
    reports it). The files themselves stay on `main`; the leaderboard website reads each one from there.
- **`badges/*.json`** — auto-generated by [`count_badges`](count_badges.py) from the same tree, in
    the shields.io endpoint schema (`{"schemaVersion": 1, "label": "datasets", "message": "10", ...}`).
    The README badges point shields.io at their raw URLs, so the counts follow `main`.
- **`task_figures/`** — auto-generated by [`task_figures`](task_figures.py) from the task YAMLs, one
    directory per task name; `index.json` maps each task to its files. Rebuilt from scratch on every run,
    so removed tasks drop out. Taskviz is pinned in `pyproject.toml`'s `web` dependency group.
- **`results/all_results.json`** — produced by [`aggregate_results`](aggregate_results.py) reading
    the `_results` tree. Keyed by issue number; idempotent (existing keys preserved).

## The workflows

| Workflow                                                                                          | Trigger                                                                                                                                                          | Effect                                                                                                                                                                                                         |
| ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [`upload_benchmark_result.yaml`](../../../.github/workflows/upload_benchmark_result.yaml)         | Issue labeled `result-submission`                                                                                                                                | Three jobs in sequence: (1) validate the JSON and commit to `_results`; (2) call `aggregate_benchmark_results.yaml`; (3) close the issue.                                                                      |
| [`aggregate_benchmark_results.yaml`](../../../.github/workflows/aggregate_benchmark_results.yaml) | `workflow_call` (from upload) **or** `workflow_dispatch` (manual)                                                                                                | Rebuilds `_web/results/all_results.json` from the full `_results` tree. Idempotent; pushes only if the aggregate changed.                                                                                      |
| [`regenerate_entities.yaml`](../../../.github/workflows/regenerate_entities.yaml)                 | Push to `main` touching `src/MEDS_DEV/**`, `README.md`, `CONTRIBUTORS.md`, `templates/**`, `pyproject.toml`, `uv.lock` or the workflow, plus `workflow_dispatch` | Reruns `meds-dev-collate-entities`, `meds-dev-collate-api`, `meds-dev-write-count-badges` and `meds-dev-render-task-figures` and pushes `_web/entities/*.json`, `_web/badges/*.json` and `_web/task_figures/`. |
| [`task_figures.yaml`](../../../.github/workflows/task_figures.yaml)                               | PR touching `src/MEDS_DEV/tasks/**` (or the renderer, its pin, or workflow)                                                                                      | Renders every task's figures, uploads them as the `task-figures` run artifact, and puts the changed tasks' tables in the job summary. Writes nothing.                                                          |

### Concurrency

The submission workflow uses a `concurrency: { group: upload-benchmark-results }` group to
serialize back-to-back label events on a single submission stream — two near-simultaneous
submissions wait for each other instead of racing on `_results`. The aggregator inherits this
serialization because it's a `workflow_call`-chained job; the regen workflow uses
`cancel-in-progress: true` since each run regenerates from main's latest state and a newer run
fully supersedes any in-flight one.

The aggregation and regen workflows both push to `_web` but deliberately do **not** share a
concurrency group: GitHub keeps at most one pending run per group and cancels the older pending
run when a new one queues, so a shared group could silently drop an entity regen or a
submission's aggregation (leaving its issue open). Instead, each workflow retries a rejected push
after `git pull --rebase`. Since they write disjoint paths (`results/` vs. `entities/`, `badges/` and `task_figures/`),
the rebase cannot conflict.

## Schema cheat sheet

### Result blob (`_results/<n>/result.json`)

```json
{
  "dataset": "MIMIC-IV",
  "task": "mortality/in_icu/first_24h",
  "model": "meds_tab/large",
  "timestamp": "2025-10-17T17:49:30+00:00",
  "result": {
    "samples_equally_weighted": {
      "roc_auc_score": 0.66,
      "...": "..."
    },
    "subjects_equally_weighted": {
      "...": "..."
    }
  },
  "version": "0.0.15.dev5+g14303bc87"
}
```

`NaN` values in `result` are sanitized to `null` at write time so the JSON is strict. See
`MEDS_DEV.results._sanitize_nan_inf`.

### Entity manifest (e.g., `_web/entities/datasets.json`)

A flat record keyed by entity name (relative path under `src/MEDS_DEV/<datasets|tasks|models>/`):

```json
{
  "MIMIC-IV": {
    "name": "MIMIC-IV",
    "data": {
      "type": "dataset",
      "entity": {
        "<contents of dataset.yaml>": "..."
      },
      "readme": "<contents of README.md>",
      "refs": "<contents of refs.bib>",
      "predicates": {
        "<contents of predicates.yaml>": "..."
      },
      "requirements": [
        "MIMIC-IV-MEDS==0.1.0"
      ]
    },
    "children": []
  }
}
```

Category nodes (parents with a `README.md`) carry only `type` and `readme`, plus a `children` list
naming their descendants. Categories without a README are skipped — direct deeper descendants are
linked under the next category up.

### Docs pages (`_web/entities/docs.json`)

The markdown pages that the entity manifests don't already carry: the root `README.md` and
`CONTRIBUTORS.md`, the non-empty `templates/*.md`, and every `README.md` under `src/MEDS_DEV/` outside
`datasets/`, `tasks/` and `models/`. Keyed by repo-relative path, sorted:

```json
{
  "README.md": {
    "path": "README.md",
    "title": "<first '# ' heading, else the file stem>",
    "markdown": "<file text, verbatim>"
  },
  "src/MEDS_DEV/evaluation/README.md": {
    "...": "..."
  }
}
```

### API reference (`_web/entities/api.json`)

Built with griffe from `src/` without importing the package, with Google-style docstrings parsed into
sections:

```
{"package": "MEDS_DEV", "modules": [Module, ...]}      # modules sorted by path

Module    = {"kind": "module", "path": "MEDS_DEV.utils", "file": "src/MEDS_DEV/utils.py",
             "docstring": Docstring | null, "members": [Member, ...]}
Member    = {"kind": "class" | "function" | "attribute", "name": str, "path": "MEDS_DEV.utils.temp_env",
             "lineno": int | null, "endlineno": int | null,
             "signature": str,       # "temp_env(cfg: DictConfig, ...) -> ...", "Contact(name: str, ...)",
                                     # or "NAME: annotation = value" (value cut to 200 characters)
             "docstring": Docstring | null,
             "members": [Member, ...]}  # a class's public methods and attributes; [] otherwise
Docstring = {"sections": [Section, ...]}
Section   = {"kind": "text", "text": str}
          | {"kind": "parameters" | "other_parameters" | "attributes" | "raises" | "returns" | "yields"
                     | "receives" | "warns",
             "items": [{"name": str | null, "annotation": str | null, "description": str}]}
          | {"kind": "examples", "items": [{"kind": "text" | "code", "text": str}]}
          | {"kind": "admonition", "title": str, "text": str}
```

`modules` holds the package and its modules down to `src/MEDS_DEV/<subpackage>/<module>.py`; deeper
files (model scripts such as `models/cehrbert/*.py`, dataset folders) are left out. Members are public,
defined in their module (not imported) and in source order; names bound only inside a module-level loop
are not attributes. Paths are repo-relative and nothing depends on the machine or the time, so the file
only changes when the source does.

## Adding a new dataset / task / model

After your PR merges to `main`, you don't have to do anything else. The
`regenerate_entities.yaml` workflow picks up the change automatically and pushes a new
`_web/entities/*.json`. The website starts surfacing the new entry on the next page load (cache
TTL aside; see the website's `loadAndCache.ts`).

If the change doesn't appear within a few minutes:

1. Check the latest run of `Regenerate _web Entity Manifests` in Actions.
2. If it didn't fire, your change probably didn't match the path filter (`src/MEDS_DEV/**`, the
    markdown pages, `pyproject.toml` or the workflow). Trigger it manually via `workflow_dispatch`.
3. If it ran but produced no commit, the collator decided nothing changed. Verify locally:
    ```bash
    uv run meds-dev-collate-entities --output_dir /tmp/entities --do_overwrite
    diff -u /tmp/entities/datasets.json <(curl -s https://raw.githubusercontent.com/Medical-Event-Data-Standard/MEDS-DEV/_web/entities/datasets.json)
    ```

## Submitting a benchmark result

1. Open a new issue using the **Benchmark Result Submission** template.
2. Paste your JSON between the fenced ```` ```json … ``` ```` block. The label is applied automatically
    by the issue template; if you used a different template, add `result-submission` manually.
3. The workflow validates, commits to `_results`, aggregates into `_web/results/all_results.json`,
    and closes the issue with a confirmation comment.

A result that carries a `cohort_stats` block (see [`cohort_stats/`](../../../cohort_stats/README.md)) is
compared with the stats file hosted for its dataset version. A mismatch rejects the submission like any other
validation error; if no file is hosted for that version, the result is recorded and the workflow notes it on
the issue.

If the workflow fails (validation rejects the JSON, etc.), it leaves the issue open with the
failure as a checks status. Re-edit the issue body with the corrected JSON and re-trigger by
removing and re-applying the `result-submission` label.

## Manual interventions

| Situation                                                                       | Fix                                                                                                                                               |
| ------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Auto-aggregation didn't run on a submission                                     | `gh workflow run aggregate_benchmark_results.yaml -R Medical-Event-Data-Standard/MEDS-DEV`                                                        |
| Entity manifest is stale (e.g., snuck a change in via a path the filter missed) | `gh workflow run regenerate_entities.yaml -R Medical-Event-Data-Standard/MEDS-DEV`                                                                |
| `_web` got into a bad state                                                     | Diagnose via the workflow logs; in the worst case, re-run both workflows. The aggregator and collator are both idempotent — double-runs are safe. |
