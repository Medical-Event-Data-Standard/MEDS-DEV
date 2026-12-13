"""Runs on a held-out subset: selection, the model's labels, the coverage check and the result."""

import json
import sys
from datetime import datetime
from pathlib import Path

import polars as pl
import pytest
from omegaconf import OmegaConf

from MEDS_DEV import MODELS
from MEDS_DEV.evaluation import CFG_YAML as EVAL_CFG_YAML
from MEDS_DEV.evaluation import __main__ as evaluation_main
from MEDS_DEV.evaluation.subset import TestSubset, held_out_labels, select_subset
from MEDS_DEV.models import CFG_YAML as MODEL_CFG_YAML
from MEDS_DEV.models.__main__ import main as meds_dev_model_main
from MEDS_DEV.models.steps import parse_step_graph
from MEDS_DEV.results import PACK_YAML, Result
from MEDS_DEV.results.__main__ import pack_result

TIME = datetime(2020, 1, 1)  # noqa: DTZ001 (MEDS prediction times are naive)


def make_data(
    root: Path, n_train: int = 50, n_held_out: int = 200, prevalence_every: int = 5
) -> tuple[Path, Path]:
    """A synthetic dataset (splits only) and task labels, sharded by split as `meds-dev-task` writes them."""
    dataset_dir, labels_dir = root / "data", root / "labels"
    (dataset_dir / "metadata").mkdir(parents=True)
    ids = {"train": range(n_train), "held_out": range(n_train, n_train + n_held_out)}
    pl.DataFrame(
        {"subject_id": [i for r in ids.values() for i in r], "split": [s for s, r in ids.items() for _ in r]}
    ).write_parquet(dataset_dir / "metadata" / "subject_splits.parquet")
    for split, r in ids.items():
        (labels_dir / split).mkdir(parents=True)
        pl.DataFrame(
            {
                "subject_id": list(r),
                "prediction_time": [TIME] * len(r),
                "boolean_value": [i % prevalence_every == 0 for i in r],
            }
        ).write_parquet(labels_dir / split / "0.parquet")
    return dataset_dir, labels_dir


def test_selection_counts_prevalence_and_determinism(tmp_path: Path):
    dataset_dir, labels_dir = make_data(tmp_path, n_held_out=1000, prevalence_every=10)
    held_out = held_out_labels(labels_dir, dataset_dir)
    assert held_out.height == 1000

    balanced = select_subset(held_out, TestSubset("balanced", n_positive=20, n_negative=20, seed=7))
    assert (balanced.height, balanced["boolean_value"].sum()) == (40, 20)
    again = select_subset(
        held_out.sample(fraction=1.0, shuffle=True, seed=1), TestSubset("balanced", 20, 20, seed=7)
    )
    assert again.equals(balanced)
    assert not select_subset(held_out, TestSubset("balanced", 20, 20, seed=8)).equals(balanced)

    stratified = select_subset(held_out, TestSubset("stratified", n_samples=200))
    assert stratified.height == 200
    assert stratified["boolean_value"].mean() == pytest.approx(0.1)
    assert stratified.select("subject_id").is_unique().all()

    with pytest.raises(ValueError, match="has 100 positive"):
        select_subset(held_out, TestSubset("balanced", n_positive=101, n_negative=1))


def toy_model(log_fp: Path):
    """A zero-shot-like model whose predict step copies the held-out keys of the labels it is given."""
    script = (
        "import sys, polars as pl; "
        "pl.read_parquet(sys.argv[1] + '/held_out/*.parquet')"
        ".with_columns(predicted_boolean_probability=pl.lit(0.5))"
        ".write_parquet(sys.argv[2] + '/0.parquet')"
    )
    return parse_step_graph(
        {
            "profile": "predict_only",
            "steps": {
                "predict_only": (
                    f'echo predict >> {log_fp} && {sys.executable} -c "{script}" {{labels_dir}} {{step_dir}}'
                ),
            },
        }
    )


def model_cfg(tmp_path: Path, dataset_dir: Path, labels_dir: Path, **subset):
    cfg = OmegaConf.merge(
        OmegaConf.load(MODEL_CFG_YAML),
        {
            "model": "_test/toy",
            "dataset_dir": str(dataset_dir),
            "dataset_name": "DS",
            "output_dir": str(tmp_path / "runs"),
            "task_name": "mortality/in_icu/first_24h",
            "labels_dir": str(labels_dir),
            "test_subset": subset,
        },
    )
    cfg.pop("hydra")
    return cfg


def eval_cfg(output_dir: Path, predictions_dir: Path, labels_dir: Path | None, dataset_dir: Path | None):
    cfg = OmegaConf.merge(
        OmegaConf.load(EVAL_CFG_YAML),
        {
            "predictions_dir": str(predictions_dir),
            "output_dir": str(output_dir),
            "labels_dir": str(labels_dir) if labels_dir else None,
            "dataset_dir": str(dataset_dir) if dataset_dir else None,
        },
    )
    cfg.pop("hydra")
    return cfg


def test_subset_run_evaluation_and_result(tmp_path: Path, monkeypatch):
    dataset_dir, labels_dir = make_data(tmp_path)
    log_fp = tmp_path / "log.txt"
    toy = {"step_graph": toy_model(log_fp), "model_dir": tmp_path / "model", "requirements": None}
    monkeypatch.setitem(MODELS, "_test/toy", toy)
    ran = []
    monkeypatch.setattr(evaluation_main, "run_in_env", lambda **kwargs: ran.append(kwargs["cmd"]))

    meds_dev_model_main(
        model_cfg(tmp_path, dataset_dir, labels_dir, selection="balanced", n_positive=5, n_negative=7)
    )

    task_root = tmp_path / "runs" / "DS" / "mortality/in_icu/first_24h"
    subset_root = task_root / "subset.balanced-5pos-7neg-seed0"
    subset_labels = subset_root / "labels"
    assert not (task_root / "predict").exists()  # a subset run never writes the whole-split directories
    assert pl.read_parquet(subset_labels / "train" / "0.parquet").height == 50  # train is unchanged
    assert pl.read_parquet(subset_labels / "held_out" / "0.parquet").height == 12
    predictions_dir = subset_root / "predict" / "output"
    assert pl.read_parquet(predictions_dir / "0.parquet").height == 12

    # Against the whole task's labels, the subset predictions are incomplete: the evaluation fails.
    with pytest.raises(ValueError, match="188 of 200 have no prediction"):
        evaluation_main.main(eval_cfg(tmp_path / "eval_full", predictions_dir, labels_dir, dataset_dir))
    assert ran == []

    # Against the subset's labels, they are complete; the subset block is written for packaging.
    eval_dir = tmp_path / "eval"
    evaluation_main.main(eval_cfg(eval_dir, predictions_dir, subset_labels, dataset_dir))
    assert len(ran) == 1
    block = json.loads((eval_dir / "evaluation_subset.json").read_text())
    assert block == {
        "selection": "balanced",
        "seed": 0,
        "n_samples": 12,
        "n_positive": 5,
        "of_n_samples": 200,
        "of_n_positive": 40,
    }

    (eval_dir / "results.json").write_text(json.dumps({"samples_equally_weighted": {"roc_auc_score": 0.5}}))
    pack_cfg = OmegaConf.merge(
        OmegaConf.load(PACK_YAML),
        {
            "dataset": "MIMIC-IV",
            "task": "mortality/in_icu/first_24h",
            "model": "random_predictor",
            "evaluation_fp": str(eval_dir / "results.json"),
            "result_fp": str(tmp_path / "result.json"),
        },
    )
    pack_cfg.pop("hydra")
    pack_result(pack_cfg)
    assert Result.from_json(tmp_path / "result.json").evaluation_subset == block

    # A later evaluation of the whole split in the same output_dir does not keep the stale subset block.
    full_predictions = tmp_path / "full_predictions"
    full_predictions.mkdir()
    held_out_labels(labels_dir, dataset_dir).write_parquet(full_predictions / "0.parquet")
    evaluation_main.main(eval_cfg(eval_dir, full_predictions, labels_dir, dataset_dir))
    assert not (eval_dir / "evaluation_subset.json").exists()

    # A second subset run reuses the finished steps; the subset labels are rewritten identically.
    meds_dev_model_main(
        model_cfg(tmp_path, dataset_dir, labels_dir, selection="balanced", n_positive=5, n_negative=7)
    )
    assert log_fp.read_text().split() == ["predict"]


def test_held_out_split_too_small_runs_on_the_whole_split(tmp_path: Path, monkeypatch, caplog):
    # 30 held-out prediction times, 6 positive: too few for 20 + 20, so the run is on the whole split.
    dataset_dir, labels_dir = make_data(tmp_path, n_held_out=30)
    log_fp = tmp_path / "log.txt"
    toy = {"step_graph": toy_model(log_fp), "model_dir": tmp_path / "model", "requirements": None}
    monkeypatch.setitem(MODELS, "_test/toy", toy)
    monkeypatch.setattr(evaluation_main, "run_in_env", lambda **kwargs: None)

    with caplog.at_level("WARNING"):
        meds_dev_model_main(
            model_cfg(tmp_path, dataset_dir, labels_dir, selection="balanced", n_positive=20, n_negative=20)
        )
    assert "The run is on the whole held-out split (30 prediction times, 6 positive)" in caplog.text

    subset_root = (
        tmp_path / "runs" / "DS" / "mortality/in_icu/first_24h" / "subset.balanced-20pos-20neg-seed0"
    )
    subset_labels = subset_root / "labels"
    assert pl.read_parquet(subset_labels / "held_out" / "0.parquet").height == 30
    assert not (subset_labels / "test_subset.json").exists()
    assert json.loads((subset_labels / "test_subset_whole_split.json").read_text()) == {
        "of_n_samples": 30,
        "of_n_positive": 6,
    }

    # The predictions cover the whole held-out split, and the result has no evaluation_subset block.
    predictions_dir = subset_root / "predict" / "output"
    eval_dir = tmp_path / "eval"
    evaluation_main.main(eval_cfg(eval_dir, predictions_dir, subset_labels, dataset_dir))
    evaluation_main.main(eval_cfg(tmp_path / "eval_full", predictions_dir, labels_dir, dataset_dir))
    assert not (eval_dir / "evaluation_subset.json").exists()


def test_subset_errors(tmp_path: Path, monkeypatch):
    dataset_dir, labels_dir = make_data(tmp_path)
    toy = {
        "step_graph": toy_model(tmp_path / "log.txt"),
        "model_dir": tmp_path / "model",
        "requirements": None,
    }
    monkeypatch.setitem(MODELS, "_test/toy", toy)
    cfg = model_cfg(tmp_path, dataset_dir, labels_dir, selection="stratified", n_samples=50)
    with pytest.raises(ValueError, match="test_subset applies to the held_out split"):
        meds_dev_model_main(OmegaConf.merge(cfg, {"split": "tuning"}))
    with pytest.raises(ValueError, match="needs n_samples"):
        meds_dev_model_main(
            model_cfg(tmp_path, dataset_dir, labels_dir, selection="stratified", n_positive=5)
        )
    with pytest.raises(ValueError, match="both labels_dir and dataset_dir"):
        evaluation_main.main(eval_cfg(tmp_path / "eval", tmp_path, labels_dir, None))
