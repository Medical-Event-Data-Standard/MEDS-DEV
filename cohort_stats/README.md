# Cohort stats

One file per dataset, dataset version and task, describing the cohort that the task extracts from that
dataset: how many samples and subjects, the prevalence, the same per split, and the age, history, year and
sex distributions. The files are written by the cohort module of
[`meds_summary_stats`](https://github.com/Medical-Event-Data-Standard/meds_summary_stats) and hold aggregates only: small cells
are suppressed, counts are rounded, and there are no subject identifiers, timestamps, codes or digests of
rows.

They serve two purposes:

1. **Tracking task changes.** Each file records the sha256 of the task definition it was extracted with
    (`task.config_sha256`), so a file that no longer describes its task can be found without access to any
    data.
2. **Checking result submissions.** A submitter can compare their cohort with the hosted file when packaging
    a result, and MEDS-DEV repeats the comparison when the result is submitted.

## Layout

```
cohort_stats/<dataset>/<dataset_version>/<task>.json
```

- `<dataset>` is the MEDS-DEV dataset name (`MIMIC-IV`), or for a demo build its demo name (`MIMIC-IV-demo`),
    the name its results are recorded under. A demo build writes the full dataset's name and release into its
    `dataset.json` (the MIMIC-IV demo records `MIMIC-IV` and `2.2`, a release the full dataset also had), so
    only this name keeps a demo cohort from being compared with a full one, or the reverse.
- `<dataset_version>` is the `dataset_version` in the dataset's `metadata/dataset.json`, with every character
    other than letters, digits, `.`, `_` and `-` replaced by `_` (`2.2:0.4.0` becomes `2.2_0.4.0`). A new
    dataset version adds files next to the old ones.
- `<task>` is the MEDS-DEV task name, slashes included (`mortality/in_icu/first_24h`).

`MEDS_DEV.results.cohort_stats.hosted_stats_fp` computes the path.

## What may be committed here

- Only files written by `extract_MEDS_cohort_stats` with its default thresholds. Never edit one by hand.
- For a dataset with access restrictions, check that its data use agreement allows publishing aggregate
    statistics before opening a pull request, and say so in the pull request.
- For a dataset with access restrictions, only files from a release batch that passed
    `check_MEDS_cohort_release` (see below). Never the labels, and never a file extracted with lower
    thresholds or outside the batch, such as a one-off shared in an issue.
- No hash or digest of a cohort, of its labels or of its subjects, here or in a result. A public digest proves
    nothing, because it can be copied into a submission.

The rules `meds_summary_stats` applies to one file do not stop two files over almost the same subjects from
being subtracted to describe the few that differ: two versions of a task, or a cohort that leaves out only a
few of its dataset's subjects. The files do not record their subjects, so this is checked where the data is,
before the files come here. Whoever extracts the files for a dataset version extracts every task at once and
runs:

```bash
check_MEDS_cohort_release mortality/in_icu/first_24h=$LABELS/mortality/in_icu/first_24h ... \
	--meds-dir $DATASET_DIR --ledger $SECURE/release-ledger --record
```

It flags two of the cohorts, a cohort and its dataset, or a cohort and one released before, that differ by 1
to 19 subjects. Two kinds of flag hold a cohort back:

- **a cohort and its dataset**: the cohort leaves out only a few of the dataset's subjects;
- **a cohort and an earlier release of the same task**: for example the cohort of a changed task definition,
    or of a new dataset version.

A flag between two **different tasks** does not hold either back: both files may be committed. Subtracting
the files of such a pair can still describe the few subjects that differ, through the suppressed and rounded
cells of both files; MEDS-DEV accepts that, so that every task of a dataset can have its file.

`check_MEDS_cohort_release --record` does not record a batch that has any flag, so a batch whose only flags are
between different tasks needs a tool that applies the rule above, such as smstl's
`release_pairs = "same_task"`. The ledger holds subject IDs: it stays with the data and is never committed
here. The protections of a single file are described in
["Publishing" in `docs/cohort-stats.md`](https://github.com/Medical-Event-Data-Standard/meds_summary_stats/blob/main/docs/cohort-stats.md#publishing-what-may-leave-the-secure-side)
of `meds_summary_stats`.

The files so far come from open-access demo datasets and are examples of the format:

- `MIMIC-IV-demo/2.2_0.4.0/mortality/in_icu/first_24h.json`, from the
    [MIMIC-IV demo](https://physionet.org/content/mimic-iv-demo/2.2/) (100 patients). With 55 subjects in
    the cohort, nearly every cell is suppressed.
- `eICU-demo/2.0.1_0.4.0/mortality/in_hospital/first_24h_of_icu.json`, from the
    [eICU-CRD demo](https://physionet.org/content/eicu-crd-demo/2.0.1/). With about 1,900 subjects, most of
    the file is reported; see the next section.
- The same two tasks from the demo builds of MIMIC-IV-MEDS 0.5.1 and eICU-MEDS 0.5.0:
    `MIMIC-IV-demo/2.2_0.5.1/mortality/in_icu/first_24h.json` and
    `eICU-demo/2.0.1_0.5.0/mortality/in_hospital/first_24h_of_icu.json`. Their counts are those of the 0.4.0
    files.

Full datasets, every task each supports, extracted and checked as one release batch:

- `EHRShot-OMOP/v3.2/`: the 24 tasks [EHRSHOT](https://som-shahlab.github.io/ehrshot-website/) (OMOP MEDS ETL
    `0.7.0`, dataset version `v3.2`) supports, extracted at MEDS-DEV commit `a182f06`. The files of the 28 tasks
    unlisted for fewer than 10 positives or negatives in a split were removed, and that of
    `hypertension_to_atrial_fibrillation_1825d`, whose predicate changed.
- `INSPECT-OMOP/v1.2/`: 133 tasks of [INSPECT](https://som-shahlab.github.io/inspect-website/) (OMOP MEDS ETL
    `0.7.1` with rvandewater/OMOP_MEDS#142 applied, dataset version `v1.2`), extracted at MEDS-DEV commit
    `de5bcb0`: every task that lists INSPECT-OMOP and has at least 10 positive and 10 negative labels in each
    split (#675 unlists the others).

## Example: a larger cohort, with and without the protections

`mortality/in_hospital/first_24h_of_icu` on the eICU demo, extracted twice from the same labels: once with
the default thresholds (the hosted file), and once with the floors and the rounding turned off
(`--min-cell-size 1 --min-outcome-cell-size 0 --min-numeric-cell-size 1 --min-cohort-size 1 --round-counts 1`).
The first output is the hosted file,
[`eICU-demo/2.0.1_0.4.0/mortality/in_hospital/first_24h_of_icu.json`](eICU-demo/2.0.1_0.4.0/mortality/in_hospital/first_24h_of_icu.json).
The second is kept with `meds_summary_stats`, as
[`docs/cohort-examples/eicu_demo/unprotected.json`](https://github.com/Medical-Event-Data-Standard/meds_summary_stats/blob/main/docs/cohort-examples/eicu_demo/unprotected.json),
next to a copy of the first. Each records the thresholds it was extracted with in its `config` block. The
second one can be shown because the demo is open data. It must never be produced for publication from a
dataset with access restrictions, and such a file does not belong in this folder.

| Field                            | Default protections (hosted)       | Floors and rounding off            |
| -------------------------------- | ---------------------------------- | ---------------------------------- |
| `counts`: samples / subjects     | 2205 / 1920                        | 2206 / 1919                        |
| `counts`: positives, prevalence  | 160, 0.0724                        | 158, 0.0716                        |
| `splits`: `train`                | 1755 / 1535, 130 positives, 0.0739 | 1757 / 1534, 128 positives, 0.0729 |
| `splits`: `held_out`             | 215 / 185, outcome suppressed      | 216 / 185, 11 positives, 0.0509    |
| `splits`: `tuning`               | 235 / 200, outcome suppressed      | 233 / 200, 19 positives, 0.0815    |
| `time`: 2014                     | 1065 / 930, 80 positives, 0.0751   | 1064 / 929, 79 positives, 0.0742   |
| `age`: `30-39`                   | 140 / 125, outcome suppressed      | 142 / 127, 2 positives, 0.0141     |
| `age`: `50-59`                   | 350 / 315, outcome suppressed      | 348 / 313, 17 positives, 0.0489    |
| `age`: `70-79`                   | 525 / 445, 45 positives, 0.0865    | 524 / 445, 47 positives, 0.0897    |
| `age`: `0-17`                    | suppressed                         | 2 / 2, 0 positives, 0.0            |
| `age`: `18-29`                   | 120 / 115, outcome suppressed      | 120 / 115, 1 positive, 0.0083      |
| `age`: `90+`                     | suppressed                         | 90 / 82, 15 positives, 0.1667      |
| `sex`: `male`                    | 1310 / 1145, 85 positives, 0.0649  | 1310 / 1146, 86 positives, 0.0656  |
| `sex`: `female`                  | suppressed                         | 895 / 772, 71 positives, 0.0793    |
| `sex`: `<other>`                 | suppressed                         | 1 / 1, 1 positive, 1.0             |
| Quantiles (age, history, volume) | p5, p25, p50, p75, p95             | also p1 and p99                    |
| `quality`: samples without birth | withheld (between 1 and 19)        | 3                                  |

Cells are samples / subjects. What the protections did:

- **Rounding.** Every count is a multiple of 5, and prevalence is the ratio of the rounded counts, so the
    headline prevalence moves from 0.0716 to 0.0724. The comparison policy (counts fail at 1%, prevalence at
    1 point) is far wider than that.
- **Small cells and counts.** The 2 subjects under 18 and the 1 subject with no mapped sex are dropped, and
    so is the count of samples with no birth date (3), which is named under `quality.<suppressed>` instead.
- **No recovery by subtraction.** Totals are published, so hiding one cell is not enough: the next-smallest
    cell is hidden with it. That is why `90+` (82 subjects) and `female` (772 subjects) are gone.
- **Small outcomes.** Positives and prevalence need 20 subjects with a positive sample and 20 with a negative
    one. `held_out` (9 subjects with a positive sample), `tuning` (17) and every age bin under 60 (at most 17)
    fall short, so among the splits only `train` reports its outcome. This is the main cost of the
    protections on a cohort of this size: with a 7% outcome, a cell needs roughly 300 subjects before its
    prevalence can be shown.
- **Tails.** p1 and p99 need 20 observations beyond them on each side, which 2,206 samples do not give.

With the floors off, every cell reports its outcome, whether that is 0, 1 or anything between: the one subject
with no mapped sex has a prevalence of 1.0, which is that person's label. Two protections have no switch: ages
are top-coded at 90, and no minimum or maximum is written.

A result packaged for this cohort carries the `held_out` cell without positives or prevalence, so on a
cohort of this size the submission check compares the sizes of the held-out split, not its outcome rate. On
a full dataset the held-out cell is reported in full.

## Adding or regenerating a file

The extractor is the cohort module of `meds_summary_stats` 0.1.1, which needs Python 3.12 or later:
`pip install 'MEDS-DEV[cohort_stats]'`, or `uv sync --extra cohort_stats` in a checkout. The version is pinned
exactly, because the hosted files were written by it: when the pin moves, regenerate the files in the same
pull request. Its documentation is
[`docs/cohort-stats.md`](https://github.com/Medical-Event-Data-Standard/meds_summary_stats/blob/main/docs/cohort-stats.md).

```bash
DATASET=MIMIC-IV
TASK=mortality/in_icu/first_24h
meds-dev-task dataset=$DATASET task=$TASK dataset_dir=$DATASET_DIR output_dir=$LABELS_DIR

extract_MEDS_cohort_stats $LABELS_DIR $DATASET_DIR -o stats.json \
	--task-config src/MEDS_DEV/tasks/$TASK.yaml --task-name $TASK
```

Then move `stats.json` to the path above: under `MIMIC-IV-demo/` if `$DATASET_DIR` is a demo build
(`meds-dev-task` itself takes the registered name, `MIMIC-IV`). The extractor prints only the output path,
never data.

## Freshness check

```bash
check_MEDS_cohort_stats cohort_stats --tasks-dir src/MEDS_DEV/tasks
```

lists each file as `fresh`, `stale` (the task file has changed since), `task_missing` or `no_digest`. The
`cohort-stats-freshness` job of the *Tests* workflow runs it on every pull request and push. It **warns and
does not fail**: a stale file can only be regenerated by someone with access to that dataset, so it must not
block the pull request that edits a task. The digest also covers the whole task file, including its
`metadata` block (e.g. the list of supported datasets), so a file can be reported stale although its cohort
is unchanged.

## Checking a result

When packaging a result, give the task's label directory and the dataset (both, or neither):

```bash
meds-dev-pack-result evaluation_fp=$EVALUATION_DIR/results.json result_fp=result.json \
	dataset=$DATASET task=$TASK model=$MODEL \
	labels_dir=$LABELS_DIR dataset_dir=$DATASET_DIR
```

This extracts the stats of your cohort, compares them with the hosted file for your dataset version under the
default policy of `compare_MEDS_cohort_stats` (counts fail at 1%, prevalence at 1 point, a different task
definition always fails), and stops if they do not match. If no file is hosted for your dataset version, the
result is packaged with a warning. For a demo build, pass its demo name (`dataset=MIMIC-IV-demo`): that is the
name its result is recorded under and the folder its stats are hosted in. If you pass the other name, the
warning says so. `cohort_stats_dir=...` points to this folder when MEDS-DEV is installed
from PyPI and not run from a checkout; `dataset_version=...` supplies a version that `dataset.json` lacks.

The result then carries a compact block: the rounded headline `counts`, the `held_out` cell of
`splits.by_split`, `dataset.dataset_version` and `task.config_sha256`.

When the result is submitted, `meds-dev-process-submission --cohort_stats_dir cohort_stats` compares that
block with the hosted file of the same dataset version. A mismatch rejects the submission. A block with no
hosted file to compare with is recorded and flagged for the maintainers. A result without a block is recorded
as before.

## On the website

`meds-dev-collate-entities` lists the hosted files of each task in `_web/entities/tasks.json` (`data.cohort_stats`:
dataset, dataset version, path, headline counts and freshness), regenerated whenever a file here changes. The
[leaderboard website](https://github.com/McDermottHealthAI/MEDS-DEV) shows each task's cohorts on its task page,
read from this folder, and compares the cohort block of each result with the file of its dataset version.

## What this does and does not show

The checks catch honest mistakes: an outdated task definition, another dataset version, a cohort that was
filtered or cut short. They cannot show that a result is genuine, since every number in a hosted file is
public and can be copied.
