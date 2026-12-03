# MEDS-EIC-AR, zero-shot

See [the MEDS-EIC-AR overview](../README.md). Profile `zero_shot_materialized`, no label is used:

1. `preprocess_data` and `pretrain` (once per dataset): upstream preprocessing and next-token pretraining;
2. `infer_trajectories` (per task): for each held-out key, 20 sampled continuations of its last 128 tokens of history,
    up to 384 new tokens, with upstream's generator;
3. `predict_zero_shot_materialized` (per task): the task's full ACES criteria (`{task_criteria_path}`, with the
    dataset's `{predicates_path}`) are evaluated on the key's real history plus each generated future. The
    probability is the fraction of futures that resolve the task in which the label is true. The labels are only
    attached afterwards, for evaluation.

Upstream's own zero-shot labeler is not used: it rejects tasks such as `mortality/in_icu/first_24h`. Each
predictions directory has a `relaxations.yaml` that counts the approximations (Monte-Carlo samples, futures that
did not reach the label window, fallbacks). With the default horizon, futures may not reach long label windows.

Futures are generated for the `held_out` split only (the `infer_trajectories` step does not receive `{split}`), so
only `held_out` can be predicted.
