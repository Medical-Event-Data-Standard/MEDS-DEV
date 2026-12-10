# Result Packaging

This directory contains code to help package and load MEDS-DEV results. Results can then be submitted to
MEDS-DEV and stored in the results database by opening a "Benchmark Result Submission" GitHub issue and pasting
the packaged JSON into it (attached files are not read). GitHub limits an issue to 65,536 characters: about 100
results without bootstrap draws, but only 10 to 20 with them, so split larger batches over several issues.
Submissions are validated like `meds-dev-validate-result`, size cap included.

## Packaging a result

```bash
meds-dev-pack-result dataset=MIMIC-IV task=mortality/in_icu/first_24h model=random_predictor \
	evaluation_fp=eval/results.json result_fp=result.json \
	cohort_stats_fp=cohort_stats.json \
	model_output_dir=model_run/
meds-dev-validate-result result_fp=result.json
```

Only `evaluation_fp` is required. The other inputs each add a section:

| Input                   | Adds                                          | From                                                                      |
| ----------------------- | --------------------------------------------- | ------------------------------------------------------------------------- |
| (always)                | `model_identity.definition_sha256`            | the model's registered `model.yaml` and requirements                      |
| `cohort_stats_fp`       | `cohort`                                      | `extract_ACES_cohort_stats` (package `aces_cohort_stats`)                 |
| `model_output_dir`      | `model_identity.steps`, `compute`, `training` | the `manifest.yaml` that `meds-algorithm` writes in each step's directory |
| `extras=[top_features]` | `extras.top_features` (opt-in)                | the same manifests                                                        |

`meds-dev-evaluation` bootstraps by default (1000 resamples, `bootstrap_n_resamples`), so the evaluation file
has subject- and row-level confidence intervals and 200 per-draw AUROC and AUPRC values (`bootstrap_n_draws`)
for paired comparisons; see [Paired comparisons](#paired-comparisons). Turn it off with
`bootstrap_n_resamples=0`.

The cohort statistics come from [`aces_cohort_stats`](https://github.com/rvandewater/meds_cohort_stats), run
where the data is:

```bash
extract_ACES_cohort_stats labels/ meds/ -o cohort_stats.json \
	--task-config src/MEDS_DEV/tasks/mortality/in_icu/first_24h.yaml --task-name mortality/in_icu/first_24h
```

## Version 2 result format

```json
{
  "dataset": "MIMIC-IV",
  "task": "mortality/in_icu/first_24h",
  "model": "random_predictor",
  "timestamp": "2026-12-08T12:00:00+00:00",
  "version": "0.2.0",
  "result": {
    "samples_equally_weighted": {
      "roc_auc_score": 0.81
    },
    "subjects_equally_weighted": {
      "roc_auc_score": 0.8
    },
    "coverage": {
      "n_subjects": 185,
      "n_samples": 215,
      "round_counts": 5
    },
    "bootstrap": {
      "scheme": "poisson-hash-v1",
      "key_id": "1f7a0165fc9baf8a",
      "n_resamples": 1000,
      "level": 0.95,
      "method": "percentile",
      "ci": {
        "subject": {
          "roc_auc_score": [
            0.79,
            0.83
          ]
        },
        "row": {
          "roc_auc_score": [
            0.8,
            0.82
          ]
        }
      },
      "n_failed": {
        "subject": 0,
        "row": 0
      },
      "draws": {
        "n": 200,
        "subject": {
          "roc_auc_score": [
            0.8123,
            0.8051,
            "\u2026"
          ],
          "average_precision_score": [
            0.4412,
            0.4307,
            "\u2026"
          ]
        }
      }
    }
  },
  "schema_version": "2",
  "model_identity": {
    "definition_sha256": "\u2026",
    "steps": {
      "train": {
        "config_digest": "sha256:\u2026",
        "git_commit": "\u2026",
        "dirty": false
      }
    }
  },
  "cohort": {
    "stats_version": "0.1.0",
    "dataset": {
      "dataset_name": "MIMIC-IV",
      "dataset_version": "3.1:0.4.0",
      "etl_version": "\u2026"
    },
    "task_config_sha256": "\u2026",
    "config": {
      "min_cell_size": 20,
      "min_cohort_size": 20,
      "min_outcome_cell_size": 10,
      "round_counts": 5
    },
    "split": {
      "name": "held_out",
      "n_samples": 215,
      "n_subjects": 185,
      "outcome_suppressed": true
    },
    "withheld_metrics": [
      "binary_accuracy",
      "f1_score"
    ]
  },
  "compute": {
    "hardware": {
      "cpu_model": "AMD EPYC 7763",
      "logical_cpus": 64,
      "gpus": [
        {
          "name": "NVIDIA A100-SXM4-80GB",
          "memory_total_bytes": 85899345920
        }
      ],
      "source": "meds-algorithm"
    },
    "steps": {
      "train": {
        "wall_seconds": 3600.0,
        "peak_memory_bytes": 42000000000,
        "peak_gpu_memory_bytes": 22000000000,
        "flops": {
          "total": 1.2e+18,
          "method": "profiler"
        },
        "source": "meds-algorithm"
      }
    }
  },
  "training": {
    "train": {
      "status": "early_stopped",
      "n_iterations": 40,
      "best_iteration": 32
    }
  }
}
```

`compute`, `model_identity.steps` and `training` are keyed by MEDS-DEV step (the directories under
`<model_output_dir>/<dataset>/_shared/` and `<model_output_dir>/<dataset>/<task>/`), so every model has the
same keys whatever it is built on. Each `compute` record has exactly one `source`: `meds-algorithm` when the
step wrote a manifest (timed from inside the process), else `meds-dev` (timed around the step's command,
start-up included). FLOPs only come from the algorithm.

Runners that measure whole jobs rather than steps (e.g. smstl, from SLURM accounting) report them in
`compute.jobs`, with `source: "scheduler"`: `run` (task labels and every model step of this task) and, when
dataset-scoped steps such as pretraining ran once in their own job, `shared`. Only `wall_seconds` and
`peak_memory_bytes` (SLURM's MaxRSS):

```json
"compute": {"jobs": {"run": {"wall_seconds": 5400, "peak_memory_bytes": 31700000000, "source": "scheduler"}}}
```

A result without `schema_version` is a version 1 result and is read and validated as before. A version 2
result may be up to 16 KB (version 1: 1.5 KB).

## Paired comparisons

meds-eval resamples with shared, hash-based Poisson draws (`scheme: poisson-hash-v1`): a subject's weight in
draw `b` depends only on the key, the subject and `b`. Two models evaluated separately on the same subjects
therefore see the same reweighted subjects in each draw, and their per-draw values can be paired: the
difference `A_b - B_b` keeps the correlation between models scored on the same patients, which independent
resampling would lose (giving differences with too wide a spread). Per-draw ranks give rank distributions.

Two results' draws can be paired only if all of these match:

| Field                            | Why                                                   |
| -------------------------------- | ----------------------------------------------------- |
| `task`, `dataset`                | Same prediction problem.                              |
| `cohort.task_config_sha256`      | Same task definition.                                 |
| `cohort.dataset.dataset_version` | Same data.                                            |
| `cohort.split.name`              | Same split.                                           |
| `result.bootstrap.scheme`        | Same resampling algorithm.                            |
| `result.bootstrap.key_id`        | Same key, hence the same draws.                       |
| `cohort.coverage_matches_split`  | Each model was evaluated on the whole split (`true`). |

`cohort.coverage_matches_split` compares meds-eval's rounded count of evaluated subjects with the cohort
statistics' rounded split size. A model that skipped subjects still shares the other subjects' draws, but its
values are on a different population, so it is flagged rather than silently paired.

The subject is not tied to the task in the hash, so within a dataset a subject has the same weight in every
task's draw `b`: averaging draw `b` over tasks keeps the correlation between tasks that share patients.

## Privacy

Result files are posted publicly in GitHub issues, so the packager copies only the fields it knows, never
whole input blocks:

- **No identifiers or digests of them.** No subject IDs, event timestamps, hostnames, usernames or paths, and
    no hash over rows or over the set of subject IDs: such a digest lets anyone test a guessed membership list,
    and a published digest can be copied into another submission. The cohort is identified by the task
    definition's sha256, the dataset and ETL versions, and rounded counts. `Result` rejects a version 2 file
    that holds keys such as `subject_id`, `hostname` or `repository` anywhere.
- **Cohort counts follow `aces_cohort_stats`.** Its floors count subjects, its counts are rounded, and it
    reports an outcome only when enough subjects are positive and negative. The packager keeps only the
    evaluated split and the thresholds used.
- **Threshold metrics follow the outcome floor.** When the cohort statistics suppress the evaluated split's
    outcome, metrics computed from thresholded predictions (accuracy, F1, …) are removed from `result` and
    listed in `cohort.withheld_metrics`: on a split of known size they give back the confusion matrix. Rank and
    probability metrics (AUROC, AUPRC, Brier, calibration) stay. Without `cohort_stats_fp` this check cannot be
    made, and the packager warns.
- **Hardware is coarse.** CPU model, core count, total memory, GPU model and memory; nothing that names the
    machine or the site.
- **Draws are for rank metrics only.** With shared draws, each published draw is a known reweighting of known
    subjects. For an averaged metric (accuracy, F1, Brier score, calibration error), enough draws give back
    per-subject terms, so `Result` rejects draws of anything but AUROC and AUPRC. meds-eval publishes draws only
    with at least 10 subjects per draw and enough positive and negative subjects, and the packager withholds
    them when the cohort statistics suppress the split's outcome.
- **Top features are opt-in.** Feature codes are dataset vocabulary and can be rare or site-specific. They are
    published only with `extras=[top_features]`, and only if `meds-algorithm` filtered them to codes seen in at
    least 20 subjects (`min_subjects`); the packager refuses lower floors and caps the list at 50.

Self-reported fields (digests, compute) document a run; they do not prove it. Only a rerun does.
