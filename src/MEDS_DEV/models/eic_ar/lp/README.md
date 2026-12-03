# MEDS-EIC-AR, linear probe

See [the MEDS-EIC-AR overview](../README.md). Profile `probe`, a MEDS-EIC-AR-derived baseline:

1. `preprocess_data` and `pretrain` (once per dataset): upstream preprocessing and next-token pretraining;
2. `infer_embeddings` (per task): the frozen model's hidden state of the last token at or before each key's
    prediction time, for every split;
3. `train_probe` (per task): standardized embeddings and an L2 logistic regression fitted on the train labels;
    `C` is chosen from `0.001, 0.01, 0.1, 1, 10` by log loss on the tuning labels;
4. `predict_probe` (per task): applies the probe to the stored embeddings of the requested split, without
    running the model again.
