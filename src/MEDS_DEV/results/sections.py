"""Builders for the optional sections of a version 2 MEDS-DEV result.

A result file is published in a GitHub issue, so each builder copies only the fields listed here. Nothing
is passed through just because it was in the input. The sections come from three places:

- ``cohort``: a cohort statistics file written by ``extract_ACES_cohort_stats`` (the ``aces_cohort_stats``
  package). That package applies the disclosure control (subject floors, rounded counts, suppressed
  outcomes); this module only keeps the dataset and task identity, the thresholds, and the evaluated split.
- ``model_identity``, ``compute``, ``training``, ``extras``: the ``manifest.yaml`` files that
  ``meds-algorithm`` writes next to each command's output.
- ``model_identity.definition_sha256``: the model's registered ``model.yaml`` and requirements in
  MEDS-DEV.

No section holds subject IDs, timestamps, hostnames, paths, or digests over rows or subject-ID sets.
"""

from __future__ import annotations

import hashlib
import logging
import math
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

SCHEMA_VERSION = "2"

# Metrics whose bootstrap draws may be published (rank statistics; see `validate_draws`).
DRAWABLE_METRICS = frozenset({"roc_auc_score", "average_precision_score"})
MAX_DRAWS = 1000

# Metrics computed from thresholded predictions. On a split of known size they give back the confusion
# matrix, so they are withheld when the cohort statistics withhold that split's outcome.
THRESHOLD_METRICS = frozenset({"binary_accuracy", "f1_score", "precision", "recall", "specificity"})

COHORT_DATASET_KEYS = ("dataset_name", "dataset_version", "etl_name", "etl_version", "meds_version")
COHORT_CONFIG_KEYS = ("min_cell_size", "min_cohort_size", "min_outcome_cell_size", "round_counts")
COHORT_SPLIT_KEYS = ("n_samples", "n_subjects", "n_positive", "prevalence", "outcome_suppressed")

TRAINING_STATUSES = frozenset(
    {"converged", "max_iter", "early_stopped", "diverged", "nan_loss", "not_applicable"}
)
FLOPS_METHODS = frozenset({"analytic", "profiler", "estimate"})

# Floors below which reported top features are not published, whatever the algorithm was run with.
MIN_FEATURE_SUBJECTS = 20
MAX_TOP_K = 50

# Keys that must never appear anywhere in a published result.
FORBIDDEN_KEYS = frozenset(
    {"subject_id", "subject_ids", "hostname", "host", "username", "user", "repository", "path", "paths"}
)


def sha256_file(fp: Path | str) -> str:
    return hashlib.sha256(Path(fp).read_bytes()).hexdigest()


def _number(value: Any) -> float | int | None:
    """A finite int or float, or None. Booleans are not numbers here.

    Examples:
        >>> _number(3), _number(2.5), _number(True), _number("1"), _number(float("nan"))
        (3, 2.5, None, None, None)
    """
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _string(value: Any, max_len: int = 128) -> str | None:
    return value if isinstance(value, str) and 0 < len(value) <= max_len else None


def _drop_none(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if v is not None and v != {}}


def find_forbidden_keys(obj: Any, prefix: str = "") -> list[str]:
    """Paths of keys in ``obj`` that must not be published.

    Examples:
        >>> find_forbidden_keys({"a": {"hostname": "x"}, "b": [{"subject_id": 1}], "c": 1})
        ['a.hostname', 'b[0].subject_id']
        >>> find_forbidden_keys({"roc_auc_score": 0.5})
        []
    """
    found = []
    if isinstance(obj, Mapping):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else str(k)
            if str(k).lower() in FORBIDDEN_KEYS:
                found.append(path)
            found.extend(find_forbidden_keys(v, path))
    elif isinstance(obj, list | tuple):
        for i, v in enumerate(obj):
            found.extend(find_forbidden_keys(v, f"{prefix}[{i}]"))
    return found


# --------------------------------------------------------------------------------------------------------
# Cohort
# --------------------------------------------------------------------------------------------------------


def cohort_section(
    stats: Mapping[str, Any],
    *,
    task: str,
    split: str,
    task_yaml_fp: Path | str | None = None,
) -> dict[str, Any]:
    """The ``cohort`` section, from an ``aces_cohort_stats`` file.

    Args:
        stats: The parsed cohort statistics file.
        task: The MEDS-DEV task name the result is for.
        split: The split the predictions were evaluated on.
        task_yaml_fp: The task's registered ACES YAML. If given, its sha256 must match the one recorded in
            the statistics file, so the statistics describe the task definition the result claims.

    Raises:
        ValueError: If the statistics are for another task or task definition, or lack the split.

    Examples:
        >>> stats = {
        ...     "stats_schema_version": "1", "aces_cohort_stats_version": "0.1.0",
        ...     "dataset": {"dataset_name": "eICU", "dataset_version": "2.0.1:0.4.0", "etl_name": "x",
        ...                 "etl_version": "0.7.4", "meds_version": "0.4.1", "extra": "dropped"},
        ...     "task": {"name": "t", "config_sha256": "ab" * 32},
        ...     "config": {"min_cell_size": 20, "min_cohort_size": 20, "min_outcome_cell_size": 10,
        ...                "round_counts": 5, "quantiles": [0.5]},
        ...     "splits": {"by_split": {"held_out": {"n_samples": 215, "n_subjects": 185,
        ...                                          "outcome_suppressed": True},
        ...                             "train": {"n_samples": 1755}}},
        ...     "age_at_prediction": {"mean": 64.2},
        ... }
        >>> section = cohort_section(stats, task="t", split="held_out")
        >>> sorted(section)
        ['config', 'dataset', 'split', 'stats_version', 'task_config_sha256']
        >>> section["split"]
        {'name': 'held_out', 'n_samples': 215, 'n_subjects': 185, 'outcome_suppressed': True}
        >>> "extra" in section["dataset"], "quantiles" in section["config"]
        (False, False)
        >>> cohort_section(stats, task="other", split="held_out")
        Traceback (most recent call last):
            ...
        ValueError: Cohort statistics are for task 't', not 'other'.
        >>> cohort_section(stats, task="t", split="tuning")
        Traceback (most recent call last):
            ...
        ValueError: Cohort statistics have no split 'tuning'; they have ['held_out', 'train'].
    """
    stats_task = stats.get("task") or {}
    if stats_task.get("name") != task:
        raise ValueError(f"Cohort statistics are for task {stats_task.get('name')!r}, not {task!r}.")
    digest = stats_task.get("config_sha256")
    if task_yaml_fp is not None:
        expected = sha256_file(task_yaml_fp)
        if digest != expected:
            raise ValueError(
                f"Cohort statistics were extracted with another definition of task {task!r} "
                f"(sha256 {digest}, registered {expected}). Re-extract them with the current task YAML."
            )

    by_split = ((stats.get("splits") or {}).get("by_split")) or {}
    if split not in by_split:
        raise ValueError(f"Cohort statistics have no split {split!r}; they have {sorted(by_split)}.")
    split_stats = by_split[split]

    split_section = {"name": split}
    for k in COHORT_SPLIT_KEYS:
        v = split_stats.get(k)
        if k == "outcome_suppressed":
            if v is True:
                split_section[k] = True
        elif _number(v) is not None:
            split_section[k] = v

    return _drop_none(
        {
            "stats_version": _string(stats.get("aces_cohort_stats_version"), 32),
            "dataset": _drop_none(
                {k: _string((stats.get("dataset") or {}).get(k)) for k in COHORT_DATASET_KEYS}
            ),
            "task_config_sha256": _string(digest, 64),
            "config": _drop_none(
                {k: _number((stats.get("config") or {}).get(k)) for k in COHORT_CONFIG_KEYS}
            ),
            "split": split_section,
        }
    )


def outcome_disclosed(cohort: Mapping[str, Any] | None) -> bool | None:
    """Whether the cohort statistics publish the evaluated split's outcome; None without statistics.

    Examples:
        >>> outcome_disclosed({"split": {"name": "held_out", "n_positive": 20, "prevalence": 0.1}})
        True
        >>> outcome_disclosed({"split": {"name": "held_out", "outcome_suppressed": True}})
        False
        >>> outcome_disclosed({"split": {"name": "held_out", "n_samples": 10}})
        False
        >>> outcome_disclosed(None) is None
        True
    """
    if cohort is None:
        return None
    split = cohort.get("split") or {}
    return not split.get("outcome_suppressed", False) and "prevalence" in split


def withhold_threshold_metrics(evaluation: Any) -> tuple[Any, list[str]]:
    """Removes threshold metrics from an evaluation result, wherever they are nested.

    Returns the pruned result and the sorted names of the metrics removed.

    Examples:
        >>> ev = {
        ...     "samples_equally_weighted": {"binary_accuracy": 0.9, "roc_auc_score": 0.8},
        ...     "bootstrap": {"ci": {"subject": {"f1_score": [0.1, 0.2], "roc_auc_score": [0.7, 0.9]}}},
        ... }
        >>> pruned, removed = withhold_threshold_metrics(ev)
        >>> pruned
        {'samples_equally_weighted': {'roc_auc_score': 0.8},
         'bootstrap': {'ci': {'subject': {'roc_auc_score': [0.7, 0.9]}}}}
        >>> removed
        ['binary_accuracy', 'f1_score']
    """
    removed: set[str] = set()

    def prune(obj: Any) -> Any:
        if isinstance(obj, Mapping):
            out = {}
            for k, v in obj.items():
                if k in THRESHOLD_METRICS:
                    removed.add(k)
                    continue
                out[k] = prune(v)
            return out
        return obj

    return prune(evaluation), sorted(removed)


def withhold_draws(evaluation: Any, reason: str) -> tuple[Any, bool]:
    """Replaces published bootstrap draws by a withheld marker. Returns the result and whether any were
    removed.

    Examples:
        >>> ev = {"bootstrap": {"ci": {}, "draws": {"n": 2, "subject": {"roc_auc_score": [0.8, 0.7]}}}}
        >>> withhold_draws(ev, "outcome_floor")
        ({'bootstrap': {'ci': {}, 'draws': {'n': 0, 'withheld': 'outcome_floor'}}}, True)
        >>> withhold_draws({"bootstrap": {"ci": {}}}, "outcome_floor")
        ({'bootstrap': {'ci': {}}}, False)
    """
    draws = ((evaluation or {}).get("bootstrap") or {}).get("draws")
    if not isinstance(draws, Mapping) or not draws.get("n"):
        return evaluation, False
    bootstrap = {**evaluation["bootstrap"], "draws": {"n": 0, "withheld": reason}}
    return {**evaluation, "bootstrap": bootstrap}, True


def validate_draws(evaluation: Any) -> None:
    """Checks published bootstrap draws: rank metrics only, at most `MAX_DRAWS`, numbers or null, aligned.

    Draws of averaged metrics (accuracy, Brier score, ...) are refused: with shared resampling, each draw is a
    known reweighting of known subjects, and enough draws of an average give back per-subject terms.

    Examples:
        >>> validate_draws({"bootstrap": {"draws": {"n": 2, "subject": {"roc_auc_score": [0.8, None]}}}})
        >>> validate_draws({"bootstrap": {"draws": {"n": 0, "withheld": "outcome_floor"}}})
        >>> validate_draws({"bootstrap": {"draws": {"n": 2, "subject": {"brier_score": [0.1, 0.2]}}}})
        Traceback (most recent call last):
            ...
        ValueError: Bootstrap draws may only be published for [...], not ['brier_score'].
        >>> validate_draws({"bootstrap": {"draws": {"n": 2, "subject": {"roc_auc_score": [0.8]}}}})
        Traceback (most recent call last):
            ...
        ValueError: Bootstrap draws subject.roc_auc_score must be a list of 2 numbers or nulls.
    """
    draws = ((evaluation or {}).get("bootstrap") or {}).get("draws")
    if draws is None:
        return
    if not isinstance(draws, Mapping):
        raise ValueError("bootstrap.draws must be a mapping.")
    n = draws.get("n")
    if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= MAX_DRAWS:
        raise ValueError(f"bootstrap.draws.n must be an integer in [0, {MAX_DRAWS}], got {n!r}.")
    for level, by_metric in draws.items():
        if level in ("n", "withheld"):
            continue
        if level not in ("subject", "row") or not isinstance(by_metric, Mapping):
            raise ValueError(f"Unknown bootstrap draws level {level!r}.")
        if extra := set(by_metric) - DRAWABLE_METRICS:
            raise ValueError(
                f"Bootstrap draws may only be published for {sorted(DRAWABLE_METRICS)}, not {sorted(extra)}."
            )
        for metric, values in by_metric.items():
            ok = isinstance(values, list) and len(values) == n
            ok = ok and all(v is None or _number(v) is not None for v in values)
            if not ok:
                raise ValueError(f"Bootstrap draws {level}.{metric} must be a list of {n} numbers or nulls.")


def coverage_matches(evaluation: Any, cohort: Mapping[str, Any] | None) -> bool | None:
    """Whether the model was evaluated on as many subjects as the cohort split has (both rounded).

    None when either count is missing.

    Examples:
        >>> cohort = {"split": {"name": "held_out", "n_subjects": 185}}
        >>> coverage_matches({"coverage": {"n_subjects": 185}}, cohort)
        True
        >>> coverage_matches({"coverage": {"n_subjects": 150}}, cohort)
        False
        >>> coverage_matches({}, cohort) is None
        True
    """
    evaluated = _number(((evaluation or {}).get("coverage") or {}).get("n_subjects"))
    expected = _number(((cohort or {}).get("split") or {}).get("n_subjects"))
    if evaluated is None or expected is None:
        return None
    return evaluated == expected


# --------------------------------------------------------------------------------------------------------
# meds-algorithm manifests
# --------------------------------------------------------------------------------------------------------


SHARED_DIR_NAME = (
    "_shared"  # Mirrors MEDS_DEV.models.steps.SHARED_DIR_NAME (not imported: no model deps here).
)


def step_dirs(model_output_dir: Path | str, dataset: str, task: str) -> dict[str, Path]:
    """The directories of the MEDS-DEV steps behind a result, by step name.

    ``meds-dev-model`` runs dataset-scoped steps under ``<output_dir>/<dataset>/_shared/<step>/`` and the
    task's steps under ``<output_dir>/<dataset>/<task>/<step>/`` (the predict step in ``predict/``). Only
    those are returned, so steps run for other tasks in the same output directory are never mixed in. If
    ``model_output_dir`` does not have that layout, it is taken to be one task's directory, whose
    subdirectories are the steps.

    A step name used both by a shared step and a task step keeps the task's name; the shared one is prefixed
    with ``_shared/``.

    Examples:
        >>> import tempfile
        >>> with tempfile.TemporaryDirectory() as d:
        ...     for sub in ["D/_shared/pretrain", "D/t/a/finetune", "D/t/a/predict", "D/other/finetune"]:
        ...         (Path(d) / sub).mkdir(parents=True)
        ...     print(sorted(step_dirs(d, "D", "t/a")))
        ...     print(sorted(step_dirs(Path(d) / "D" / "t" / "a", "X", "y")))
        ['finetune', 'predict', 'pretrain']
        ['finetune', 'predict']
    """
    root = Path(model_output_dir)
    shared_root, task_root = root / dataset / SHARED_DIR_NAME, root / dataset / task
    if not task_root.is_dir():
        return {d.name: d for d in sorted(root.iterdir()) if d.is_dir()} if root.is_dir() else {}
    out = {d.name: d for d in sorted(task_root.iterdir()) if d.is_dir()}
    if shared_root.is_dir():
        for d in sorted(shared_root.iterdir()):
            if d.is_dir():
                out[d.name if d.name not in out else f"{SHARED_DIR_NAME}/{d.name}"] = d
    return dict(sorted(out.items()))


def read_manifests(model_output_dir: Path | str, dataset: str, task: str) -> dict[str, dict[str, Any]]:
    """The ``meds-algorithm`` manifest of each MEDS-DEV step behind a result, by step name.

    A step's manifest is the ``manifest.yaml`` inside its directory (see `step_dirs`); if there are several,
    the most recently modified wins. Steps without a manifest (models not built on ``meds-algorithm``) are
    left out. Manifests are only used through the section builders below.
    """
    found = {}
    for step, directory in step_dirs(model_output_dir, dataset, task).items():
        best: tuple[float, dict[str, Any]] | None = None
        for fp in directory.rglob("manifest.yaml"):
            try:
                manifest = yaml.safe_load(fp.read_text())
            except Exception as e:  # pragma: no cover - malformed files are skipped, not fatal
                logger.warning(f"Skipping unreadable manifest {fp}: {e}")
                continue
            if isinstance(manifest, dict) and (best is None or fp.stat().st_mtime > best[0]):
                best = (fp.stat().st_mtime, manifest)
        if best is not None:
            found[step] = best[1]
    return found


def model_definition_sha256(model_dir: Path | str, requirements: Path | str | None = None) -> str:
    """A sha256 over a registered model's ``model.yaml`` and requirements file.

    Examples:
        >>> import tempfile
        >>> with tempfile.TemporaryDirectory() as d:
        ...     _ = (Path(d) / "model.yaml").write_text("steps: {}")
        ...     a = model_definition_sha256(d)
        ...     _ = (Path(d) / "requirements.txt").write_text("foo==1.0")
        ...     b = model_definition_sha256(d, Path(d) / "requirements.txt")
        >>> len(a), a == b
        (64, False)
    """
    h = hashlib.sha256()
    for fp in (Path(model_dir) / "model.yaml", requirements):
        if fp is not None and Path(fp).is_file():
            h.update(Path(fp).name.encode() + b"\0" + Path(fp).read_bytes() + b"\0")
    return h.hexdigest()


def model_identity_section(
    manifests: Mapping[str, Mapping[str, Any]], *, definition_sha256: str | None = None
) -> dict[str, Any]:
    """The ``model_identity`` section: the model definition digest and each step's config digest and code.

    Examples:
        >>> manifests = {"train": {
        ...     "command": {"name": "train", "config_digest": "sha256:" + "a" * 64},
        ...     "code": {"repository": "/home/me/algo", "git_commit": "c" * 40, "dirty": False},
        ... }}
        >>> section = model_identity_section(manifests, definition_sha256="d" * 64)
        >>> sorted(section), section["steps"]["train"]["dirty"]
        (['definition_sha256', 'steps'], False)
        >>> section["steps"]["train"]["git_commit"] == "c" * 40
        True
        >>> "repository" in section["steps"]["train"]
        False
    """
    steps = {}
    for name, m in manifests.items():
        code = m.get("code") or {}
        steps[name] = _drop_none(
            {
                "config_digest": _string((m.get("command") or {}).get("config_digest"), 80),
                "git_commit": _string(code.get("git_commit"), 64),
                "dirty": code.get("dirty") if isinstance(code.get("dirty"), bool) else None,
            }
        )
    return _drop_none({"definition_sha256": definition_sha256, "steps": _drop_none(steps)})


def _hardware(resources: Mapping[str, Any]) -> dict[str, Any] | None:
    hw = resources.get("hardware")
    if not isinstance(hw, Mapping):
        return None
    gpus = []
    for gpu in hw.get("gpus") or []:
        if isinstance(gpu, Mapping) and _string(gpu.get("name")):
            gpus.append(
                _drop_none(
                    {"name": gpu["name"], "memory_total_bytes": _number(gpu.get("memory_total_bytes"))}
                )
            )
    return _drop_none(
        {
            "cpu_model": _string(hw.get("cpu_model")),
            "logical_cpus": _number(hw.get("logical_cpus")),
            "memory_total_bytes": _number(hw.get("memory_total_bytes")),
            "accelerator": _string(hw.get("accelerator"), 16),
            "gpus": gpus or None,
        }
    )


def _flops(reported: Mapping[str, Any]) -> dict[str, Any] | None:
    flops = ((reported.get("compute") or {}).get("flops")) or {}
    if not isinstance(flops, Mapping) or flops.get("method") not in FLOPS_METHODS:
        return None
    out = _drop_none({"total": _number(flops.get("total")), "per_sample": _number(flops.get("per_sample"))})
    return {**out, "method": flops["method"]} if out else None


COMPUTE_SOURCES = ("meds-algorithm", "meds-dev", "scheduler")
#: Jobs a scheduler accounted for (``compute.jobs``): the model run (task labels and every model step of this
#: task) and, when dataset-scoped steps such as pretraining ran once in a job of their own, that shared job.
COMPUTE_JOBS = ("run", "shared")
JOB_FIELDS = frozenset({"wall_seconds", "peak_memory_bytes", "source"})


def _step_measurement(m: Mapping[str, Any]) -> dict[str, Any]:
    """Time, memory and FLOPs from a ``meds-algorithm`` manifest or a MEDS-DEV step record (same shape)."""
    resources = m.get("resources") or {}
    memory = resources.get("memory") or {}
    gpu = resources.get("gpu") or {}
    peak = _number(memory.get("peak_process_tree_pss_bytes"))
    if peak is None:
        peak = _number(memory.get("peak_process_tree_rss_bytes"))
    return _drop_none(
        {
            "wall_seconds": _number(resources.get("wall_seconds")),
            "peak_memory_bytes": peak,
            "peak_gpu_memory_bytes": _number(gpu.get("peak_allocated_bytes")),
            "flops": _flops(m.get("reported") or {}),
        }
    )


def compute_section(
    manifests: Mapping[str, Mapping[str, Any]],
    measured: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """The ``compute`` section: per-step time, memory and FLOPs, plus the hardware, each with its source.

    Each step has one record, never two. A step's measurements come from its ``meds-algorithm`` manifest when
    it has one (``source: "meds-algorithm"``), which times the model's own work from inside the process; else
    from what MEDS-DEV measured around the step's command (``measured``, ``source: "meds-dev"``), which also
    counts start-up. FLOPs only come from the algorithm. Hardware comes from MEDS-DEV's measurements when
    there are any, so it is recorded the same way for every model, else from the manifests; it is reported
    once when every step ran on the same hardware, else per step.

    Examples:
        >>> hw = {"cpu_model": "AMD EPYC", "logical_cpus": 32, "hostname": "node7",
        ...       "gpus": [{"name": "A100", "memory_total_bytes": 80, "uuid": "x"}]}
        >>> manifests = {"train": {"resources": {
        ...     "wall_seconds": 12.5,
        ...     "memory": {"peak_process_tree_pss_bytes": 100, "peak_process_tree_rss_bytes": 120},
        ...     "gpu": {"peak_allocated_bytes": 50, "peak_reserved_bytes": 60, "source": "torch.cuda"},
        ...     "hardware": hw,
        ...   }, "reported": {"compute": {"flops": {"total": 1.5e12, "method": "analytic"}}}}}
        >>> section = compute_section(manifests)
        >>> section["hardware"]
        {'cpu_model': 'AMD EPYC', 'logical_cpus': 32, 'gpus': [{'name': 'A100', 'memory_total_bytes': 80}],
         'source': 'meds-algorithm'}
        >>> section["steps"]["train"]
        {'wall_seconds': 12.5, 'peak_memory_bytes': 100, 'peak_gpu_memory_bytes': 50,
         'flops': {'total': 1500000000000.0, 'method': 'analytic'}, 'source': 'meds-algorithm'}

        MEDS-DEV's measurement fills the steps without a manifest, and never overrides a manifest:

        >>> measured = {
        ...     "train": {"resources": {"wall_seconds": 14.0}},
        ...     "predict": {"resources": {"wall_seconds": 3.0, "hardware": {"cpu_model": "AMD EPYC"}}},
        ... }
        >>> section = compute_section(manifests, measured)
        >>> section["steps"]["train"]["wall_seconds"], section["steps"]["train"]["source"]
        (12.5, 'meds-algorithm')
        >>> section["steps"]["predict"]
        {'wall_seconds': 3.0, 'source': 'meds-dev'}
        >>> section["hardware"]
        {'cpu_model': 'AMD EPYC', 'source': 'meds-dev'}
    """
    measured = measured or {}
    steps: dict[str, dict[str, Any]] = {}
    for name in sorted(set(manifests) | set(measured)):
        if name in manifests:
            record, source = _step_measurement(manifests[name]), "meds-algorithm"
        else:
            record = _step_measurement({"resources": (measured[name] or {}).get("resources")})
            source = "meds-dev"
        if record:
            steps[name] = {**record, "source": source}

    hardware, hw_source = {}, "meds-dev"
    for name, m in measured.items():
        if hw := _hardware((m or {}).get("resources") or {}):
            hardware[name] = hw
    if not hardware:
        hw_source = "meds-algorithm"
        for name, m in manifests.items():
            if hw := _hardware(m.get("resources") or {}):
                hardware[name] = hw

    distinct = {repr(sorted(hw.items())) for hw in hardware.values()}
    if len(distinct) == 1:
        return _drop_none(
            {"hardware": {**next(iter(hardware.values())), "source": hw_source}, "steps": steps}
        )
    for name, hw in hardware.items():
        if name in steps:
            steps[name]["hardware"] = {**hw, "source": hw_source}
    return _drop_none({"steps": steps})


def validate_compute(compute: Any) -> None:
    """Checks the ``compute`` section: one record per step, each with a known source.

    ``compute.jobs`` holds what a job scheduler accounted for a whole job (``source: "scheduler"``, e.g.
    SLURM's elapsed time and MaxRSS), for runners that measure jobs rather than steps: the ``run`` job and, if
    any, the ``shared`` job of dataset-scoped steps (pretraining). Only time and peak memory.

    Examples:
        >>> validate_compute({"steps": {"train": {"wall_seconds": 1.0, "source": "meds-dev"}}})
        >>> validate_compute({"steps": {"train": {"wall_seconds": 1.0}}})
        Traceback (most recent call last):
            ...
        ValueError: compute.steps.train.source must be one of ('meds-algorithm', 'meds-dev'), got None.
        >>> validate_compute({"steps": {"train": {"flops": {"total": 1.0}, "source": "meds-dev"}}})
        Traceback (most recent call last):
            ...
        ValueError: compute.steps.train.flops can only be reported by the algorithm (source 'meds-algorithm').
        >>> validate_compute({"jobs": {"run": {"wall_seconds": 600, "peak_memory_bytes": 2**30,
        ...                                    "source": "scheduler"}}})
        >>> validate_compute({"jobs": {"run": {"wall_seconds": 600, "gpu": "A100", "source": "scheduler"}}})
        Traceback (most recent call last):
            ...
        ValueError: compute.jobs.run: unknown job or fields.
    """
    if compute is None:
        return
    if not isinstance(compute, Mapping) or not isinstance(compute.get("steps", {}), Mapping):
        raise ValueError("compute.steps must be a mapping of step name to record.")
    if unknown := sorted(set(compute) - {"steps", "hardware", "jobs"}):
        raise ValueError(f"compute has unknown fields: {unknown}.")
    jobs = compute.get("jobs", {})
    if not isinstance(jobs, Mapping):
        raise ValueError("compute.jobs must be a mapping of job name to record.")
    for name, record in jobs.items():
        if name not in COMPUTE_JOBS or not isinstance(record, Mapping) or set(record) - JOB_FIELDS:
            raise ValueError(f"compute.jobs.{name}: unknown job or fields.")
        for key in ("wall_seconds", "peak_memory_bytes"):
            v = record.get(key)
            if v is not None and (isinstance(v, bool) or not isinstance(v, int | float) or v < 0):
                raise ValueError(f"compute.jobs.{name}.{key} must be a non-negative number.")
    records = {f"compute.steps.{n}": r for n, r in compute.get("steps", {}).items()}
    records.update({f"compute.jobs.{n}": r for n, r in jobs.items()})
    if "hardware" in compute:
        records["compute.hardware"] = compute["hardware"]
    for path, record in records.items():
        if not isinstance(record, Mapping) or record.get("source") not in COMPUTE_SOURCES:
            got = record.get("source") if isinstance(record, Mapping) else record
            raise ValueError(f"{path}.source must be one of {COMPUTE_SOURCES}, got {got!r}.")
        if "flops" in record and record["source"] != "meds-algorithm":
            raise ValueError(f"{path}.flops can only be reported by the algorithm (source 'meds-algorithm').")


def training_section(manifests: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The ``training`` section: what each step reported about its own training, by MEDS-DEV step name.

    Examples:
        >>> training_section({"train": {"reported": {"training": {
        ...     "status": "early_stopped", "n_iterations": 40, "best_iteration": 32, "note": "x"}}},
        ...  "predict": {}})
        {'train': {'status': 'early_stopped', 'n_iterations': 40, 'best_iteration': 32}}
        >>> training_section({"train": {"reported": {"training": {"status": "weird"}}}})
        {}
    """
    out = {}
    for name, m in manifests.items():
        t = (m.get("reported") or {}).get("training")
        if not isinstance(t, Mapping) or t.get("status") not in TRAINING_STATUSES:
            continue
        out[name] = _drop_none(
            {
                "status": t["status"],
                "n_iterations": _number(t.get("n_iterations")),
                "best_iteration": _number(t.get("best_iteration")),
            }
        )
    return out


def validate_training(training: Any) -> None:
    """Checks the ``training`` section: per step, a known status and integer iteration counts only.

    The packager only writes such records; this also checks results built elsewhere.

    Examples:
        >>> validate_training({"train": {"status": "converged", "n_iterations": 40}})
        >>> validate_training({"train": {"status": "max_iterations"}})
        Traceback (most recent call last):
            ...
        ValueError: training.train.status must be one of [...], got 'max_iterations'.
        >>> validate_training({"train": {"status": "converged", "log": "..."}})
        Traceback (most recent call last):
            ...
        ValueError: training.train has unknown fields: ['log'].
        >>> validate_training({"train": {"status": "converged", "n_iterations": 1.5}})
        Traceback (most recent call last):
            ...
        ValueError: training.train.n_iterations must be a non-negative integer.
    """
    if training is None:
        return
    if not isinstance(training, Mapping):
        raise ValueError("training must be a mapping of step name to record.")
    for name, record in training.items():
        path = f"training.{name}"
        if not isinstance(record, Mapping):
            raise ValueError(f"{path} must be a mapping.")
        if unknown := sorted(set(record) - {"status", "n_iterations", "best_iteration"}):
            raise ValueError(f"{path} has unknown fields: {unknown}.")
        if record.get("status") not in TRAINING_STATUSES:
            raise ValueError(
                f"{path}.status must be one of {sorted(TRAINING_STATUSES)}, got {record.get('status')!r}."
            )
        for key in ("n_iterations", "best_iteration"):
            v = record.get(key)
            if v is not None and (
                isinstance(v, bool) or not isinstance(v, int | float) or v < 0 or v != int(v)
            ):
                raise ValueError(f"{path}.{key} must be a non-negative integer.")


def _top_features(name: str, block: Any) -> dict[str, Any] | None:
    if not isinstance(block, Mapping):
        return None
    config = block.get("config") or {}
    min_subjects, top_k = _number(config.get("min_subjects")), _number(config.get("top_k"))
    if min_subjects is None or min_subjects < MIN_FEATURE_SUBJECTS:
        logger.warning(
            f"Not publishing {name} top features: they were filtered with min_subjects={min_subjects}, "
            f"below {MIN_FEATURE_SUBJECTS}."
        )
        return None
    top_k = min(int(top_k or MAX_TOP_K), MAX_TOP_K)
    features = []
    for f in block.get("features") or []:
        if not isinstance(f, Mapping):
            continue
        rank, code, importance = (
            _number(f.get("rank")),
            _string(f.get("code"), 256),
            _number(f.get("importance")),
        )
        if rank is None or code is None:
            continue
        features.append(_drop_none({"rank": int(rank), "code": code, "importance": importance}))
    features = sorted(features, key=lambda f: f["rank"])[:top_k]
    if not features:
        return None
    return {"config": {"min_subjects": min_subjects, "top_k": top_k}, "features": features}


def extras_section(manifests: Mapping[str, Mapping[str, Any]], include: Iterable[str]) -> dict[str, Any]:
    """The opt-in ``extras`` section. Only the extras named in ``include`` are read.

    The only extra so far is ``top_features``, the feature codes an algorithm reported as most important.
    Codes are dataset vocabulary, so they are only published when asked for, and only if the algorithm
    filtered them with at least ``MIN_FEATURE_SUBJECTS`` subjects per code.

    Examples:
        >>> block = {"config": {"min_subjects": 20, "top_k": 2}, "features": [
        ...     {"rank": 2, "code": "B", "importance": 0.1}, {"rank": 1, "code": "A", "importance": 0.2},
        ...     {"rank": 3, "code": "C", "importance": 0.05}]}
        >>> manifests = {"train": {"reported": {"top_features": block}}}
        >>> extras_section(manifests, include=[])
        {}
        >>> extras_section(manifests, include=["top_features"])["top_features"]["train"]["features"]
        [{'rank': 1, 'code': 'A', 'importance': 0.2}, {'rank': 2, 'code': 'B', 'importance': 0.1}]
        >>> block["config"]["min_subjects"] = 5
        >>> extras_section(manifests, include=["top_features"])
        {}
        >>> extras_section(manifests, include=["anything_else"])
        Traceback (most recent call last):
            ...
        ValueError: Unknown extras ['anything_else']; known extras are ['top_features'].
    """
    include = set(include)
    if unknown := include - {"top_features"}:
        raise ValueError(f"Unknown extras {sorted(unknown)}; known extras are ['top_features'].")
    out: dict[str, Any] = {}
    if "top_features" in include:
        by_command = {}
        for name, m in manifests.items():
            if tf := _top_features(name, (m.get("reported") or {}).get("top_features")):
                by_command[name] = tf
        if by_command:
            out["top_features"] = by_command
    return out
