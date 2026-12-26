# Curiosity, compute-optimal (zero-shot)

`curiosity/small`'s steps, with the model size and training budget set compute-optimally for the dataset:

1. An isoFLOP study of this family on the dataset (head size 64, two or more layers, context 8,192, cosine schedule
    over each run's FLOP budget, learning rate from a shared prior), with the scale-ladder planner.
2. Budget = min(1e18 FLOPs, the budget past which the dataset's tuning loss stops improving); size = the study's
    optimum at that budget.
3. That run, used zero-shot on the dataset's tasks (SGLang generation, package sampling defaults).

**Interim.** Until a `scale` step picks the size from the data (McDermottHealthAI/meds-algorithm#37), `config.yaml`
holds one dataset's study result, and each dataset's runs use the commit that holds its settings (see the header of
`config.yaml`):

| dataset  | budget     | size         | epochs | final tuning loss |
| -------- | ---------- | ------------ | ------ | ----------------- |
| MIMIC-IV | 1e18 (cap) | w512 L8, 34M | ~1.3   | 0.828             |

`vocabulary_size` and `train_windows` are left empty: pretrain reads them from the data.

This commit holds the MIMIC-IV settings, the ones behind the submitted MIMIC-IV results (meds-algorithm-curiosity
0.1.10; futures generated for up to 365 days, so tasks with longer horizons are scored on truncated futures). CDSL
(9e15 FLOPs, w192 L3) and NWICU (1e18, w576 L9) have their study results and will be added with their runs.
