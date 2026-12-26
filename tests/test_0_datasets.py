import json
import warnings
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import polars as pl
import pytest
from aces.config import PlainPredicateConfig
from meds_testing_helpers.dataset import MEDSDataset
from omegaconf import OmegaConf

from MEDS_DEV import DATASETS
from MEDS_DEV.datasets import __main__ as datasets_main
from tests.utils import NAME_AND_DIR, run_command

MAX_UNCOVERED_PREDICATE_CODE_MATCHER_FRACTION = 0.10


def test_non_dataset_breaks():
    non_dataset = "_not_supported"
    while non_dataset in DATASETS:
        non_dataset = f"_{non_dataset}"

    with TemporaryDirectory() as root_dir:
        output_dir = Path(root_dir) / "output"
        run_command(
            "meds-dev-dataset",
            test_name="Non-dataset should error",
            hydra_kwargs={
                "dataset": non_dataset,
                "output_dir": str(output_dir.resolve()),
            },
            should_error=True,
            want_err_msg=f"Dataset {non_dataset} not currently configured",
        )


@pytest.mark.integration
def test_datasets_configured(demo_dataset: NAME_AND_DIR):
    dataset_name, demo_dataset_dir = demo_dataset

    # Check validity
    try:
        MEDSDataset(root_dir=demo_dataset_dir)
    except Exception as e:
        raise AssertionError(f"Failed to validate dataset {dataset_name} from {demo_dataset_dir}") from e


@pytest.mark.integration
def test_dataset_predicate_codes_covered(demo_dataset: NAME_AND_DIR):
    dataset_name, demo_dataset_dir = demo_dataset
    predicates_path = DATASETS[dataset_name]["predicates"]

    assert predicates_path is not None, f"Dataset {dataset_name} does not define a predicates file"

    predicates_config = OmegaConf.to_container(OmegaConf.load(predicates_path), resolve=True)
    predicate_code_matchers = {
        name: (config["code"], PlainPredicateConfig(code=config["code"]))
        for name, config in predicates_config["predicates"].items()
        if "expr" not in config
    }

    matchers = {}
    for name, (code_config, predicate) in predicate_code_matchers.items():
        matcher_key = json.dumps(code_config, sort_keys=True)
        matchers.setdefault(matcher_key, {"predicate": predicate, "names": []})["names"].append(name)

    assert matchers, f"Dataset {dataset_name} does not define any plain predicate code matchers"

    data_files = sorted((demo_dataset_dir / "data").rglob("*.parquet"))
    assert data_files, f"No MEDS event files found for demo dataset {dataset_name}"

    coverage = (
        pl.scan_parquet([str(path) for path in data_files])
        .select(
            matcher["predicate"].MEDS_eval_expr().fill_null(False).any().alias(f"matcher_{i}")
            for i, matcher in enumerate(matchers.values())
        )
        .collect()
        .row(0, named=True)
    )

    uncovered = [
        (matcher_key, matcher["names"])
        for i, (matcher_key, matcher) in enumerate(matchers.items())
        if not coverage[f"matcher_{i}"]
    ]
    uncovered_fraction = len(uncovered) / len(matchers)
    uncovered_details = "\n".join(
        f"  - {matcher_key} (predicates: {', '.join(names)})" for matcher_key, names in uncovered
    )

    if uncovered:
        warnings.warn(
            f"Dataset {dataset_name} demo does not cover {len(uncovered)}/{len(matchers)} "
            f"({uncovered_fraction:.1%}) unique predicate code matchers:\n{uncovered_details}",
            stacklevel=1,
        )

    assert uncovered_fraction <= MAX_UNCOVERED_PREDICATE_CODE_MATCHER_FRACTION, (
        f"Dataset {dataset_name} demo leaves {uncovered_fraction:.1%} of unique predicate code matchers "
        f"uncovered, exceeding the allowed "
        f"{MAX_UNCOVERED_PREDICATE_CODE_MATCHER_FRACTION:.1%}:\n{uncovered_details}"
    )


@pytest.mark.integration
def test_dataset_subgroups_match_demo(demo_dataset: NAME_AND_DIR):
    dataset_name, demo_dataset_dir = demo_dataset
    subgroups_path = DATASETS[dataset_name]["subgroups"]
    if subgroups_path is None:
        pytest.skip(f"Dataset {dataset_name} has no subgroups file")

    subgroups = OmegaConf.to_container(OmegaConf.load(subgroups_path), resolve=True)
    codes = (
        pl.scan_parquet([str(path) for path in (demo_dataset_dir / "data").rglob("*.parquet")])
        .select(pl.col("code").unique())
        .collect()
    )
    for attribute, groups in subgroups.items():
        matches = codes.select(
            "code",
            n=pl.sum_horizontal(
                PlainPredicateConfig(code=matcher["code"]).MEDS_eval_expr().fill_null(False).cast(pl.Int32)
                for matcher in groups.values()
            ),
        ).filter(pl.col("n") > 0)
        assert len(matches), f"No code of the {dataset_name} demo matches a group of {attribute}"
        doubles = matches.filter(pl.col("n") > 1)["code"].to_list()
        assert not doubles, f"{dataset_name}: codes in more than one group of {attribute}: {doubles}"


def test_select_build_command():
    commands = {"build_full": "full-cmd", "build_demo": "demo-cmd"}

    assert datasets_main._select_build_command("D", commands, demo=False) == "full-cmd"
    assert datasets_main._select_build_command("D", commands, demo=True) == "demo-cmd"

    with pytest.raises(ValueError, match="does not declare a build_demo command"):
        datasets_main._select_build_command("D", {"build_full": "full-cmd"}, demo=True)


def test_main_selects_build_command(monkeypatch, tmp_path):
    output_dir = tmp_path / "output"
    build_dir = tmp_path / "build"
    build_dir.mkdir()
    run_in_env = Mock()

    @contextmanager
    def fake_temp_env(cfg, requirements):
        yield build_dir, "env"

    monkeypatch.setattr(
        datasets_main,
        "DATASETS",
        {"D": {"commands": {"build_full": "build {output_dir}"}, "requirements": []}},
    )
    monkeypatch.setattr(datasets_main, "temp_env", fake_temp_env)
    monkeypatch.setattr(datasets_main, "run_in_env", run_in_env)

    cfg = OmegaConf.create(
        {"dataset": "D", "demo": False, "output_dir": str(output_dir), "do_overwrite": False}
    )
    datasets_main.main.__wrapped__(cfg)

    run_in_env.assert_called_once_with(
        f"build {output_dir}",
        str(output_dir),
        env="env",
        do_overwrite=False,
        cwd=build_dir,
    )


@pytest.mark.parametrize("explicit_raw_dir", [False, True])
def test_main_formats_raw_input_dir(monkeypatch, tmp_path, explicit_raw_dir):
    output_dir = tmp_path / "output"
    build_dir = tmp_path / "build"
    build_dir.mkdir()
    raw_dir = tmp_path / "downloads"
    run_in_env = Mock()

    @contextmanager
    def fake_temp_env(cfg, requirements):
        yield build_dir, "env"

    monkeypatch.setattr(
        datasets_main,
        "DATASETS",
        {"D": {"commands": {"build_full": "build {raw_input_dir} {temp_dir}"}, "requirements": []}},
    )
    monkeypatch.setattr(datasets_main, "temp_env", fake_temp_env)
    monkeypatch.setattr(datasets_main, "run_in_env", run_in_env)

    cfg = {"dataset": "D", "demo": False, "output_dir": str(output_dir), "do_overwrite": False}
    if explicit_raw_dir:
        cfg["raw_input_dir"] = str(raw_dir)
    datasets_main.main.__wrapped__(OmegaConf.create(cfg))

    expected_raw_dir = raw_dir.resolve() if explicit_raw_dir else build_dir.resolve() / "raw"
    assert run_in_env.call_args.args[0] == f"build {expected_raw_dir} {build_dir.resolve()}"


def test_main_overwrite_keeps_hydra_logs(monkeypatch, tmp_path):
    output_dir = tmp_path / "output"
    (output_dir / ".logs").mkdir(parents=True)
    (output_dir / ".logs" / "meds_dev_dataset.log").write_text("current run log")
    (output_dir / "data").mkdir()
    (output_dir / "data" / "0.parquet").write_text("stale output")
    (output_dir / ".done").touch()
    build_dir = tmp_path / "build"
    build_dir.mkdir()
    run_in_env = Mock()

    @contextmanager
    def fake_temp_env(cfg, requirements):
        yield build_dir, "env"

    monkeypatch.setattr(
        datasets_main,
        "DATASETS",
        {"D": {"commands": {"build_full": "build {output_dir}"}, "requirements": []}},
    )
    monkeypatch.setattr(datasets_main, "temp_env", fake_temp_env)
    monkeypatch.setattr(datasets_main, "run_in_env", run_in_env)

    cfg = {"dataset": "D", "demo": False, "output_dir": str(output_dir), "do_overwrite": True}
    datasets_main.main.__wrapped__(OmegaConf.create(cfg))

    run_in_env.assert_called_once()
    assert sorted(p.name for p in output_dir.iterdir()) == [".logs"]
    assert (output_dir / ".logs" / "meds_dev_dataset.log").read_text() == "current run log"
