# Result Packaging

This directory contains code to help package and load MEDS-DEV results. Results can then be submitted to
MEDS-DEV and stored in the results database by submitting GitHub issues and attaching these packaged files.

A result can also carry a compact block of rounded cohort counts, checked against the cohort stats hosted in
[`cohort_stats/`](../../../cohort_stats/README.md): pass `labels_dir=...` and `dataset_dir=...` to
`meds-dev-pack-result`. The check is off unless both are given, and it needs the `cohort_stats` extra.

A result can also carry the time and peak memory of the jobs that ran the model, for the website to show
what each model costs: an optional `compute` block of what the job scheduler accounted (e.g. SLURM's `sacct`;
smstl adds it when it fetches results). `run` is the job that ran the model for the task; `shared`, when
dataset-scoped steps such as pretraining ran once in a job of their own, that job:

```json
"compute": {"jobs": {"run": {"wall_seconds": 5400, "peak_memory_bytes": 31744000000, "source": "scheduler"},
                     "shared": {"wall_seconds": 86000, "peak_memory_bytes": 120000000000, "source": "scheduler"}}}
```

Each job may also say what it was allocated: `cpus`, `gpus`, `gpu_type` (e.g. `a100`) and `cpu_seconds`
(SLURM's TotalCPU). No node or host names. Only these fields are accepted (see [`compute.py`](compute.py)).

A result can also say that the run did not simply succeed, with an optional `status` block of booleans (see
[`status.py`](status.py)):

| Field         | Meaning                                                                        | Metrics     |
| ------------- | ------------------------------------------------------------------------------ | ----------- |
| `unsupported` | the model does not support this task or dataset, so it was not run (not a bug) | none (`{}`) |
| `failed`      | the run broke: a bug, a crash, or running out of time or memory                | none (`{}`) |
| `converged`   | whether training converged; `false` with metrics means "read with care"        | as usual    |

```json
{
  "dataset": "MIMIC-IV",
  "task": "...",
  "model": "...",
  "result": {},
  "status": {
    "failed": true
  },
  "compute": {
    "jobs": {
      "run": {
        "wall_seconds": 28800,
        "peak_memory_bytes": 68000000000,
        "source": "scheduler"
      }
    }
  }
}
```

A result can also say why it was submitted, with an optional `submission` block (see
[`submission.py`](submission.py)), which `meds-dev-submit --reason ... --notes ...` adds: `reason` is one of
`new`, `reproduction` (a rerun to check an existing result), `hardware` (a rerun on different hardware or
software) or `correction` (it replaces an earlier, wrong result), and `notes` is public free text of at most
280 characters, such as the hardware it ran on:

```json
"submission": {"reason": "hardware", "notes": "Rerun on 1x H100 (bf16) instead of the A100 of the first run."}
```

## Submitting results

`meds-dev-submit` validates packed results and opens the GitHub issues that record them (and, for a model
that is not in MEDS-DEV yet, the pull request that adds it). See the README's "Adding your result to
MEDS-DEV" section and [`submit.py`](submit.py).
