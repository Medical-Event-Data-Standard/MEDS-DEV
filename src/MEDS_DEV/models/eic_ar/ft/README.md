# MEDS-EIC-AR, fine-tuned

See [the MEDS-EIC-AR overview](../README.md). Profile `finetune`, a MEDS-EIC-AR-derived baseline:

1. `preprocess_data` and `pretrain` (once per dataset): upstream preprocessing and next-token pretraining;
2. `train_finetune` (per task): the pretrained model with `Linear(hidden, 1)` on the hidden state of the last
    token at or before the prediction time; every parameter is updated on the train labels (same schedule as
    [`eic_ar/sup`](../sup/); the tuning labels drive early stopping);
3. `predict_finetune` (per task): scores the keys of the requested split.
