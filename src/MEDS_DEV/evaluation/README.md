# MEDS-DEV Evaluation

MEDS-DEV evaluation is standardized through the standalone
[meds-eval](https://github.com/florian6973/meds-eval) package.

## Coverage check

`meds-dev-evaluation` checks the predictions against the labels when it is given both `labels_dir` and
`dataset_dir`: every held-out prediction time of `labels_dir` must have exactly one prediction, and there must be
no other predictions. Otherwise the evaluation fails, so a model that predicts only part of the held-out split
cannot silently give metrics. Only counts are reported. Without the two arguments, a warning is logged.

## Evaluating on a test subset

A model that is too costly to run on the whole held-out split can run on a subset that MEDS-DEV chooses from the
labels, with a fixed seed:

```bash
meds-dev-model model=curiosity/small ... test_subset.selection=balanced \
	test_subset.n_positive=20 test_subset.n_negative=20 test_subset.seed=0
meds-dev-model model=curiosity/small ... test_subset.selection=stratified test_subset.n_samples=1000
```

- `balanced`: `n_positive` positive and `n_negative` negative held-out prediction times.
- `stratified`: `n_samples` held-out prediction times at the held-out prevalence (`round(n_samples × prevalence)`
    positives).

The task-scoped steps receive a copy of the task's labels whose held-out split holds only the subset (the train
and tuning splits are unchanged), and run under `<output_dir>/<dataset>/<task>/subset.<name>/`, apart from a run
on the whole split. Evaluate with `labels_dir=<output_dir>/<dataset>/<task>/subset.<name>/labels` (and
`dataset_dir`): the subset's counts are written next to `results.json` as `evaluation_subset.json`, and
`meds-dev-pack-result` records them in the result's `evaluation_subset` block (`selection`, `seed`, `n_samples`,
`n_positive`, `of_n_samples`, `of_n_positive`; no subject IDs).

When the held-out split is too small for the subset (fewer positive or negative prediction times than a `balanced`
subset asks for, or fewer prediction times than a `stratified` one), the run is on the whole held-out split
instead, with a warning: the subset's `labels/` is a copy of the task's labels, no `evaluation_subset` block is
written, and the result is an ordinary whole-split result. The held-out totals are written to
`labels/test_subset_whole_split.json`. This lets one subset configuration run over many tasks, including tasks
whose held-out split is smaller than the subset.

Metrics on a subset are not comparable with metrics on the whole held-out split: under `balanced` selection the
prevalence is 50%, which changes the average precision, calibration error, accuracy and F1. The AUROC does not
depend on the prevalence, but with 20 + 20 prediction times its standard error is about 0.07.
