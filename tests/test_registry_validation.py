"""Fast registry and configuration validation tests.

These tests verify that all datasets, tasks, and models load correctly and have valid metadata, without
building any datasets, creating venvs, or running any heavy integration steps.
"""

import re
from pathlib import Path

from aces.config import PlainPredicateConfig
from omegaconf import OmegaConf

from MEDS_DEV import DATASETS, MODELS, TASKS
from MEDS_DEV.datasets import SUBGROUP_NAMES_YAML


def test_datasets_registry_populated():
    assert len(DATASETS) > 0, "DATASETS registry should contain at least one dataset"


def test_tasks_registry_populated():
    assert len(TASKS) > 0, "TASKS registry should contain at least one task"


def test_models_registry_populated():
    assert len(MODELS) > 0, "MODELS registry should contain at least one model"


def test_all_datasets_have_metadata():
    for name, dataset in DATASETS.items():
        assert "metadata" in dataset, f"Dataset {name} missing metadata"
        assert dataset["metadata"] is not None, f"Dataset {name} has None metadata"
        assert dataset["metadata"].description, f"Dataset {name} missing description"
        assert dataset["metadata"].contacts, f"Dataset {name} missing contacts"


def test_all_datasets_state_their_access_policy():
    """Every dataset.yaml must set `access_policy` itself: without it, the metadata silently defaults to
    `private_single_use`, and the website shows no access level."""
    from importlib.resources import files

    import yaml

    for path in sorted(Path(str(files("MEDS_DEV.datasets"))).rglob("*/dataset.yaml")):
        metadata = yaml.safe_load(path.read_text()).get("metadata") or {}
        assert "access_policy" in metadata, f"{path.parent.name}/dataset.yaml has no metadata.access_policy"


def test_all_datasets_have_commands():
    for name, dataset in DATASETS.items():
        commands = dataset.get("commands")
        assert commands is not None, f"Dataset {name} missing commands"
        # build_full is required; build_demo is optional (its absence means the dataset has no demo recipe,
        # and the dataset will be skipped from the integration-test demo lane — see tests/conftest.py).
        assert "build_full" in commands, f"Dataset {name} missing build_full command"


def test_all_datasets_have_predicates():
    for name, dataset in DATASETS.items():
        predicates = dataset.get("predicates")
        assert predicates is not None, f"Dataset {name} missing predicates file"
        assert predicates.exists(), f"Dataset {name} predicates file does not exist: {predicates}"


def _subgroups(path) -> dict:
    return OmegaConf.to_container(OmegaConf.load(path), resolve=True)


def test_subgroups_use_shared_names():
    """A group must mean the same in every dataset, so its attribute and name come from one list."""
    names = _subgroups(SUBGROUP_NAMES_YAML)
    paths = {name: dataset["subgroups"] for name, dataset in DATASETS.items() if dataset["subgroups"]}
    assert paths, "No dataset has a subgroups file"

    for dataset, path in paths.items():
        for attribute, groups in _subgroups(path).items():
            assert attribute in names, f"{dataset}: unknown attribute {attribute}"
            unknown = set(groups) - set(names[attribute])
            assert not unknown, (
                f"{dataset}: {attribute} has groups that are not in the shared list: {unknown}"
            )


def test_subgroups_matchers_valid_and_disjoint():
    """Every group is a plain ACES code matcher, and no code is in two groups of one attribute."""
    for dataset, spec in DATASETS.items():
        for attribute, groups in (_subgroups(spec["subgroups"]) if spec["subgroups"] else {}).items():
            exact, patterns = {}, {}
            for group, matcher in groups.items():
                where = f"{dataset}: {attribute}/{group}"
                assert set(matcher) == {"code"}, f"{where} must have the key 'code' and no other"
                PlainPredicateConfig(code=matcher["code"]).MEDS_eval_expr()

                code = matcher["code"]
                if isinstance(code, dict) and "regex" in code:
                    patterns[group] = code["regex"]
                    continue
                for value in [code] if isinstance(code, str) else code["any"]:
                    assert value not in exact, f"{where} repeats {value}, which is in {exact.get(value)}"
                    exact[value] = group

            for group, pattern in patterns.items():
                overlap = {c for c, g in exact.items() if g != group and re.search(pattern, c)}
                assert not overlap, (
                    f"{dataset}: {attribute}/{group} also matches codes of other groups: {overlap}"
                )


def test_all_tasks_have_criteria():
    for name, task in TASKS.items():
        assert "criteria_fp" in task, f"Task {name} missing criteria_fp"
        criteria = task["criteria_fp"]
        assert criteria.exists(), f"Task {name} criteria file does not exist: {criteria}"


def test_all_tasks_supported_datasets_valid():
    """Every dataset listed in a task's supported_datasets must exist in the DATASETS registry."""
    for name, task in TASKS.items():
        metadata = task.get("metadata")
        if metadata is None or metadata.supported_datasets is None:
            continue
        for dataset in metadata.supported_datasets:
            assert dataset in DATASETS, (
                f"Task {name} references unsupported dataset '{dataset}'. "
                f"Valid datasets: {', '.join(DATASETS.keys())}"
            )


def test_all_models_have_metadata():
    for name, model in MODELS.items():
        assert "metadata" in model, f"Model {name} missing metadata"
        assert model["metadata"] is not None, f"Model {name} has None metadata"
        assert model["metadata"].description, f"Model {name} missing description"


def test_model_display_names_unique():
    """Display names (optional) tell models apart where they are shown instead of the keys, e.g. the
    website."""
    keys_by_name = {}
    for name, model in MODELS.items():
        display_name = model["metadata"].display_name
        if display_name is not None:
            keys_by_name.setdefault(display_name.strip(), []).append(name)
    shared = {k: v for k, v in keys_by_name.items() if len(v) > 1}
    assert not shared, f"Models share a display_name: {shared}"


def test_all_models_have_step_graphs():
    """Every registered model lists explicit steps, one of which is the predict step."""
    for name, model in MODELS.items():
        graph = model["step_graph"]
        assert graph.steps, f"Model {name} has no steps"
        assert graph.predict_step is not None, f"Model {name} has no predict step"


def test_all_models_requirements_exist_if_declared():
    """If a model declares a requirements file, verify it exists on disk."""
    for name, model in MODELS.items():
        reqs = model.get("requirements")
        if reqs is not None:
            assert reqs.exists(), f"Model {name} requirements file does not exist: {reqs}"


def test_task_dataset_coverage():
    """At least one task should reference at least one dataset, ensuring the integration test matrix is non-
    empty."""
    datasets_with_tasks = set()
    for task in TASKS.values():
        metadata = task.get("metadata")
        if metadata and metadata.supported_datasets:
            datasets_with_tasks.update(metadata.supported_datasets)

    # This is informational — not all datasets may have tasks yet, so we just check the set is non-empty
    assert len(datasets_with_tasks) > 0, "No tasks reference any datasets — integration test matrix is empty"
