# LightGBM (KineticSystems EHR baseline)

The LightGBM baseline of
[Steinberg, Ahmed and Wornow (ML4H 2026)](https://openreview.net/pdf?id=aC4vidBsiC), "A Simple LightGBM
Baseline Beats Most Deep Learning Methods for Structured EHR Prediction". In that paper, this one
paper-agnostic baseline beat 81% of the proposed deep learning methods on 34 MIMIC-III/MIMIC-IV tasks
from 20 papers.

This model runs the [`meds-algorithm-ks-lightgbm`](https://pypi.org/project/meds-algorithm-ks-lightgbm/) package
(pinned to `0.1.0`, [source](https://github.com/McDermottHealthAI/meds-algo-ks-lightgbm)), built with the
[MEDS algorithm template](https://github.com/McDermottHealthAI/MEDS_algorithm_template). The package does
not reimplement the method. On first use it fetches the authors' code
([`KineticSystems/lightgbm-ehr-baseline`](https://github.com/KineticSystems/lightgbm-ehr-baseline) at
commit `707acf1`) and builds it from the authors' own lockfiles, including their Rust featurizer and
LightGBM trainer. This directory holds no code: `model.yaml` calls the package's `ks-lightgbm` command.

## Model

- **Window:** a sample's events run from the latest `HOSPITAL_ADMISSION` event at or before the
    prediction time (or the subject's first event when there is none) up to and including the prediction
    time. This follows the paper's single-visit setting.
- **Features:** the authors' featurizer. It produces per-code counts and recencies, numeric summaries
    (mean, standard deviation, min, max, median, latest, delta, first and last recency), and window
    aggregates. Static (time-less) codes become presence columns through a small patch.
- **Representations:** `summary` (the whole window) and `visit_halves`. The latter adds earlier and recent
    blocks, split at half the median window length on the train split (the paper's t_median/2).
- **Training:** a 50-trial random search over the representation and LightGBM parameters. Each trial
    fits on the train split, with early stopping on AUROC on the tuning split. The prediction is the
    uniform logit average of the five best trials.
- **Vocabulary:** codes of the train split; codes seen only in other splits are dropped.

It uses the `supervised` profile:

1. `preprocess_data` (run once per dataset, shared by every task): normalizes the MEDS shards without
    labels.
2. `train_supervised` (per task): fits the vocabulary and runs the search on the train and tuning labels.
3. `predict_supervised` (per task): scores the requested split's keys.

## Differences from the paper

- The paper exported each study's own cohort and features to MEDS. Here the model sees whatever the
    MEDS-DEV dataset holds, and the visit is defined by one admission code prefix.
- The paper's multi-visit setting (current and prior visit columns) is not in the authors' released
    code, so it is not used.
- Static codes are an extension: the authors' featurizer reads only timed events.

## Requirements and known limitations

- Linux or macOS, with `git`, a Rust toolchain (`cargo`) and network access on first use. Building the
    authors' code takes about 1–2 minutes; set `KS_LIGHTGBM_RUNTIME_DIR` to shared storage to build it
    once per cluster.
- It runs on CPU. Each prediction time gets a temporary copy of its window's events, so disk use grows
    with the number of prediction times times the window length.
- The authors' repository has no license. The package does not redistribute it; it fetches it at the
    pinned commit.

## Citation

See [`refs.bib`](refs.bib).
