import logging
from pathlib import Path

import hydra
import meds
from omegaconf import DictConfig, OmegaConf

from ..evaluation.subset import TestSubset, write_subset_labels
from ..utils import run_in_env, temp_env
from . import CFG_YAML, MODELS, task_criteria_path
from .steps import (
    SHARED_DIR_NAME,
    PlannedStep,
    StepGraph,
    TaskInputs,
    plan_steps,
    resolve_overwrite,
    run_planned_steps,
)

logger = logging.getLogger(__name__)


def task_inputs(cfg: DictConfig) -> list[TaskInputs]:
    """Returns the tasks of a run: `tasks` (with `labels_root`), or the single `task_name`."""
    tasks = cfg.get("tasks", None)
    if tasks:
        if cfg.get("task_criteria_path", None):
            raise ValueError(
                "task_criteria_path cannot be combined with tasks; each task uses its registered criteria "
                "file."
            )
        labels_root = cfg.get("labels_root", None)
        if not labels_root:
            raise ValueError(
                "labels_root must be set when tasks is set; task labels are read from labels_root/<task>."
            )
        return [
            TaskInputs(
                name=str(task),
                labels_dir=str(Path(labels_root) / str(task)),
                task_criteria_path=task_criteria_path(str(task)),
            )
            for task in tasks
        ]

    task_name = cfg.get("task_name", None)
    if not task_name:
        return []
    labels_dir = cfg.get("labels_dir", None)
    return [
        TaskInputs(
            name=str(task_name),
            labels_dir=str(labels_dir) if labels_dir else None,
            task_criteria_path=task_criteria_path(str(task_name), cfg.get("task_criteria_path", None)),
        )
    ]


def subset_tasks(
    tasks: list[TaskInputs], subset: TestSubset | None, output_dir: Path | str, dataset_name: str | None
) -> tuple[list[TaskInputs], list[tuple[TaskInputs, Path]]]:
    """Points each task at its subset labels, when the run is on a subset of the held-out split.

    Returns the tasks to plan, and for each one the (whole-task inputs, subset label directory) pair whose
    labels must be written before the steps run.

    Examples:
        >>> tasks = [TaskInputs("t1", "/labels/t1", "/c/t1.yaml")]
        >>> subset_tasks(tasks, None, "/runs", "D") == (tasks, [])
        True
        >>> planned, to_write = subset_tasks(tasks, TestSubset("balanced", n_positive=20, n_negative=20),
        ...                                  "/runs", "D")
        >>> planned
        [TaskInputs(name='t1/subset.balanced-20pos-20neg-seed0',
                    labels_dir='/runs/D/t1/subset.balanced-20pos-20neg-seed0/labels',
                    task_criteria_path='/c/t1.yaml')]
        >>> [(t.labels_dir, d.as_posix()) for t, d in to_write]
        [('/labels/t1', '/runs/D/t1/subset.balanced-20pos-20neg-seed0/labels')]
        >>> subset_tasks([TaskInputs("t1")], TestSubset("stratified", n_samples=100), "/runs", "D")
        Traceback (most recent call last):
            ...
        ValueError: test_subset needs the task's labels (labels_dir or labels_root) to choose the subset.
    """
    if subset is None:
        return tasks, []
    planned, to_write = [], []
    for task in tasks:
        if not task.labels_dir:
            raise ValueError(
                "test_subset needs the task's labels (labels_dir or labels_root) to choose the subset."
            )
        run_name = f"{task.name}/subset.{subset.name}"
        labels_dir = Path(output_dir) / str(dataset_name) / run_name / "labels"
        planned.append(TaskInputs(run_name, str(labels_dir), task.task_criteria_path))
        to_write.append((task, labels_dir))
    return planned, to_write


def plan_from_cfg(
    cfg: DictConfig, graph: StepGraph, model_dir: Path, tasks: list[TaskInputs] | None = None
) -> list[PlannedStep]:
    """Plans a model run from the `meds-dev-model` configuration (for `tasks`, by default its tasks)."""
    step_dirs = cfg.get("step_dirs", None) or {}
    if isinstance(step_dirs, DictConfig):
        step_dirs = OmegaConf.to_container(step_dirs, resolve=True)

    selected = graph.closure(cfg.get("steps", None), provided=set(step_dirs))

    dataset_name = cfg.get("dataset_name", None)
    shared_root = None
    if cfg.get("model_initialization_dir", None) and dataset_name:
        # Reuse the shared (dataset-scoped) steps of an earlier run, whose output_dir was
        # model_initialization_dir.
        shared_root = Path(cfg.model_initialization_dir) / dataset_name / SHARED_DIR_NAME

    return plan_steps(
        graph,
        selected,
        output_dir=Path(cfg.output_dir),
        dataset_name=dataset_name,
        dataset_dir=cfg.dataset_dir,
        model_dir=model_dir,
        tasks=task_inputs(cfg) if tasks is None else tasks,
        split=cfg.get("split", None) or meds.held_out_split,
        demo=cfg.get("demo", False),
        predicates_path=cfg.get("predicates_path", None),
        shared_root=shared_root,
        step_dirs=step_dirs,
        model_config=model_config_path(cfg.get("model_config", None)),
        model_seed=model_seed(cfg.get("model_seed", None)),
    )


def model_seed(seed: int | str | None) -> int:
    """The run's `model_seed`: a nonnegative integer, 0 when not set.

    Examples:
        >>> model_seed(None), model_seed(3), model_seed("7")
        (0, 3, 7)
        >>> model_seed(-1)
        Traceback (most recent call last):
            ...
        ValueError: model_seed must be a nonnegative integer, got -1.
        >>> model_seed("x")
        Traceback (most recent call last):
            ...
        ValueError: model_seed must be a nonnegative integer, got 'x'.
    """
    if seed is None:
        return 0
    if isinstance(seed, bool) or not str(seed).isdigit():
        raise ValueError(f"model_seed must be a nonnegative integer, got {seed!r}.")
    return int(seed)


def model_config_path(model_config: str | None) -> str | None:
    """The run's `model_config` file as an absolute path, or None; it must exist.

    Examples:
        >>> model_config_path(None) is None
        True
        >>> model_config_path("/no/such/config.yaml")
        Traceback (most recent call last):
            ...
        FileNotFoundError: model_config /no/such/config.yaml is not a file.
    """
    if not model_config:
        return None
    path = Path(model_config)
    if not path.is_file():
        raise FileNotFoundError(f"model_config {model_config} is not a file.")
    return str(path.resolve())


@hydra.main(version_base=None, config_path=str(CFG_YAML.parent), config_name=CFG_YAML.stem)
def main(cfg: DictConfig):
    if cfg.model not in MODELS:
        raise ValueError(f"Model {cfg.model} not currently configured. Available models: {MODELS.keys()}")

    model = MODELS[cfg.model]

    subset_cfg = cfg.get("test_subset", None)
    subset = TestSubset.from_cfg(OmegaConf.to_container(subset_cfg) if subset_cfg is not None else None)
    split = cfg.get("split", None) or meds.held_out_split
    if subset is not None and split != meds.held_out_split:
        raise ValueError(f"test_subset applies to the {meds.held_out_split} split; split is {split}.")
    tasks, to_write = subset_tasks(task_inputs(cfg), subset, cfg.output_dir, cfg.get("dataset_name", None))

    # Plan (and validate) every step before creating environments or running anything.
    planned = plan_from_cfg(cfg, model["step_graph"], model["model_dir"], tasks)
    overwrite = resolve_overwrite(cfg.get("overwrite", None), cfg.get("do_overwrite", False))

    Path(cfg.output_dir).mkdir(parents=True, exist_ok=True)
    # Only task-scoped steps read labels, so the subset labels are written only if some of them run.
    if any(p.task_name is not None and not p.external for p in planned):
        for task, labels_dir in to_write:
            write_subset_labels(task.labels_dir, cfg.dataset_dir, labels_dir, subset)
    with temp_env(cfg, model["requirements"], python=model.get("python")) as (_temp_dir, env):
        run_planned_steps(
            planned,
            run_in_env,
            env=env,
            overwrite=overwrite,
            lock_timeout=cfg.get("lock_timeout", 24 * 60 * 60),
        )

    logger.info(f"Model {cfg.model} finished successfully.")


if __name__ == "__main__":  # pragma: no cover
    main()
