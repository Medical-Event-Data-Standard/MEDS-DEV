# MEDS-EIC-AR

[MEDS_EIC_AR](https://github.com/mmcdermott/MEDS_EIC_AR) ("everything is code", autoregressive) is a Llama-style
generative model over MEDS data. Every event becomes tokens: its code, its value (binned into quantiles) and the
time since the previous event (binned into delta tokens). The model is pretrained by next-token prediction, with
no labels, and generates continuations of a subject's timeline.

All four models below run the
[`meds-algorithm-eic-ar`](https://pypi.org/project/meds-algorithm-eic-ar/) package (pinned to `0.1.0`,
[source](https://github.com/florian6973/meds-algo-eic-ar-dual)), which calls upstream MEDS_EIC_AR `0.5.1` and was
built with the [MEDS algorithm template](https://github.com/McDermottHealthAI/MEDS_algorithm_template). These
directories hold no code: each `model.yaml` calls the package's `eic-ar` command with one profile.

| Model                | Profile                  | What it is                                                                                |
| -------------------- | ------------------------ | ----------------------------------------------------------------------------------------- |
| [`eic_ar/zs`](zs/)   | `zero_shot_materialized` | Upstream workflow: pretrain, generate futures, evaluate the task on them.                 |
| [`eic_ar/sup`](sup/) | `supervised`             | Same architecture, randomly initialized, with a linear head trained on the task's labels. |
| [`eic_ar/ft`](ft/)   | `finetune`               | The pretrained model with a linear head, every parameter updated on the task's labels.    |
| [`eic_ar/lp`](lp/)   | `probe`                  | A logistic regression on the frozen pretrained model's hidden state.                      |

Only `zs` follows the upstream package. Upstream has no classification head, so `sup`, `ft` and `lp` are
MEDS-EIC-AR-derived baselines and must be reported as such. Their design choices are listed in the package's
[implementation report](https://github.com/florian6973/meds-algo-eic-ar-dual/blob/main/IMPLEMENTATION_REPORT.md).

## Shared steps

- `preprocess_data` (once per dataset): upstream preprocessing. Codes and subjects below upstream's frequency
    thresholds are dropped; the vocabulary and the value and time bins are fitted on the train split.
- `pretrain` (once per dataset; `zs`, `ft` and `lp`): upstream next-token pretraining with upstream's defaults.
    Each model directory pretrains its own copy: MEDS-DEV does not share a step between models.

`demo=true` uses upstream's own demo mode (a 2-layer model, sequences of 20 tokens, 10 training steps). It is a
smoke test, not a scientific setting.

## Known limitations

- Upstream makes no convergence claim at scale, and neither does this package.
- Every requested key gets a prediction. A key with no history left after upstream's filtering gets a fallback
    (the train-label prevalence, or for `zs` the mean of the other keys); the counts are recorded in each
    predictions directory, in `coverage.json`.
- Pretraining samples random windows of records longer than the context; that sampling cannot be seeded upstream,
    so runs are not bit-for-bit reproducible.
