# MEDS-EIC-AR, supervised

See [the MEDS-EIC-AR overview](../README.md). Profile `supervised`, a MEDS-EIC-AR-derived baseline:

1. `preprocess_data` (once per dataset): upstream preprocessing;
2. `train_supervised` (per task): upstream's model architecture, randomly initialized, with `Linear(hidden, 1)`
    on the hidden state of the last token at or before the prediction time, trained end to end on the train
    labels (AdamW with upstream's pretraining learning rate and weight decay, cosine schedule, up to 5,000 steps;
    the tuning labels drive early stopping);
3. `predict_supervised` (per task): scores the keys of the requested split.
