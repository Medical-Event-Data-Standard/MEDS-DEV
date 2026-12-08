# Result Packaging

This directory contains code to help package and load MEDS-DEV results. Results can then be submitted to
MEDS-DEV and stored in the results database by submitting GitHub issues and attaching these packaged files.

A result can also carry a compact block of rounded cohort counts, checked against the cohort stats hosted in
[`cohort_stats/`](../../../cohort_stats/README.md): pass `labels_dir=...` and `dataset_dir=...` to
`meds-dev-pack-result`. The check is off unless both are given, and it needs the `cohort_stats` extra.

More to come on this later!
