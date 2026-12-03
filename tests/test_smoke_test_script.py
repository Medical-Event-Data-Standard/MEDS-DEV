"""Fast tests for ``scripts/smoke_test.py``: which steps it plans and where their outputs go.

Nothing here runs a MEDS-DEV tool; every test only builds the plan (or prints it with ``--dry_run``). The
script is not part of the package, so it is loaded from its path.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

import pytest

_SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "smoke_test.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("smoke_test", _SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    # Its dataclasses resolve their (string) annotations through sys.modules, so register it first.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


smoke_test = _load_module()


def _args(tmp_path: Path, **kwargs) -> argparse.Namespace:
    defaults = {
        "model": None,
        "task": None,
        "dataset": None,
        "dataset_dir": None,
        "predicates_path": None,
        "raw_input_dir": None,
        "work_dir": tmp_path / "work",
        "demo_model": None,
        "overwrite": False,
        "dry_run": True,
    }
    return argparse.Namespace(**{**defaults, **kwargs})


def _meds_dir(parent: Path) -> Path:
    """An empty folder with the layout of a MEDS dataset (enough for the script's check)."""
    (parent / "data").mkdir(parents=True)
    (parent / "metadata").mkdir()
    return parent


def _steps(plan) -> list[str]:
    return [s.name for s in plan.steps]


def test_defaults_run_the_whole_chain_on_the_mimic_demo(tmp_path):
    plan = smoke_test.make_plan(_args(tmp_path))
    assert _steps(plan) == ["dataset", "task", "model", "evaluation"]
    assert (plan.dataset, plan.task, plan.model) == (
        smoke_test.DEFAULT_DATASET,
        smoke_test.DEFAULT_TASK,
        smoke_test.DEFAULT_MODEL,
    )
    assert plan.build_demo
    assert plan.root == (tmp_path / "work").resolve() / f"{smoke_test.DEFAULT_DATASET}-demo"


def test_a_dataset_alone_only_builds_its_demo(tmp_path):
    plan = smoke_test.make_plan(_args(tmp_path, dataset="eICU"))
    assert _steps(plan) == ["dataset"]
    assert plan.task is None and plan.model is None


def test_a_task_alone_picks_a_supported_demo(tmp_path):
    from MEDS_DEV import TASKS

    plan = smoke_test.make_plan(_args(tmp_path, task=smoke_test.DEFAULT_TASK))
    assert _steps(plan) == ["dataset", "task"]
    assert plan.dataset in TASKS[smoke_test.DEFAULT_TASK]["metadata"].supported_datasets


def test_a_local_dataset_is_used_instead_of_a_demo(tmp_path):
    local = _meds_dir(tmp_path / "data" / "MEDS")
    plan = smoke_test.make_plan(
        _args(tmp_path, dataset="MIMIC-IV", dataset_dir=local, model="random_predictor")
    )
    assert _steps(plan) == ["task", "model", "evaluation"]
    assert not plan.build_demo
    assert plan.dataset_dir == local.resolve()
    assert plan.root.parent == (tmp_path / "work").resolve()
    assert plan.root.name.startswith("MIMIC-IV-MEDS-")


def test_local_datasets_with_the_same_folder_name_get_separate_work_folders(tmp_path):
    roots = {
        smoke_test.make_plan(
            _args(tmp_path, dataset="MIMIC-IV", dataset_dir=_meds_dir(tmp_path / v / "MEDS"))
        ).root
        for v in ("v1", "v2")
    }
    assert len(roots) == 2


@pytest.mark.parametrize("name", ["../elsewhere", "/abs", "a/b", "..", ".hidden", "x..y"])
def test_path_like_dataset_names_are_rejected(tmp_path, name):
    local = _meds_dir(tmp_path / "MEDS")
    with pytest.raises(SystemExit, match="no paths"):
        smoke_test.make_plan(_args(tmp_path, dataset=name, dataset_dir=local))


def test_unknown_names_suggest_the_closest_match(tmp_path):
    with pytest.raises(SystemExit, match="Did you mean: random_predictor"):
        smoke_test.make_plan(_args(tmp_path, model="random_predicter"))


def test_an_unregistered_dataset_needs_predicates_for_a_task(tmp_path):
    local = _meds_dir(tmp_path / "MEDS")
    with pytest.raises(SystemExit, match="--predicates_path"):
        smoke_test.make_plan(_args(tmp_path, dataset="my_site", dataset_dir=local, model="random_predictor"))


def test_dry_run_prints_the_commands_and_runs_nothing(tmp_path, capsys):
    work = tmp_path / "work"
    assert smoke_test.main(["--work_dir", str(work), "--dry_run"]) == 0
    out = capsys.readouterr().out
    for tool in ("meds-dev-dataset", "meds-dev-task", "meds-dev-model", "meds-dev-evaluation"):
        assert f"$ {tool} " in out
    assert not work.exists()
