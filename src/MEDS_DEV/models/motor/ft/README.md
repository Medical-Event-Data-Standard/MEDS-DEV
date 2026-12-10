# MOTOR, fine-tuned

See [the MOTOR overview](../README.md). Profile `finetune`, ported from ORA's fine-tuning script:

1. `preprocess_data` and `pretrain` (once per dataset): conversion, tokenizer and MOTOR task, then MOTOR
    pretraining;
2. `train_finetune` (per task): the pretrained encoder with a two-class head, every parameter updated on the
    train labels; a learning-rate grid and early stopping both read the tuning labels only;
3. `predict_finetune` (per task): scores the keys of the requested split.
