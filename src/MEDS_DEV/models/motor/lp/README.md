# MOTOR, linear probe

See [the MOTOR overview](../README.md). Profile `probe`, ORA's default evaluation path:

1. `preprocess_data` and `pretrain` (once per dataset): conversion, tokenizer and MOTOR task, then MOTOR
    pretraining;
2. `infer_embeddings` (per task): the frozen model's representation at each labelled key's prediction time,
    for every split;
3. `train_probe` (per task): ORA's linear probe, a cross-validated logistic regression scored by AUROC, fitted
    on the train labels;
4. `predict_probe` (per task): applies the probe to the stored embeddings of the requested split.
