"""Cohort checks for results: was a result evaluated on the cohort MEDS-DEV expects?

MEDS-DEV hosts one privacy-protected stats file per dataset, dataset version and task under ``cohort_stats/``
at the root of the repository (see ``cohort_stats/README.md``), produced by
``meds_summary_stats.cohort`` (https://github.com/Medical-Event-Data-Standard/meds_summary_stats). This module

- places those files (:func:`hosted_stats_fp`),
- reduces a stats document to the compact block a result carries (:func:`compact_block`,
    :func:`validate_block`),
- extracts the stats of a submitter's cohort and compares them with the hosted file when a result is packaged
    (:func:`cohort_block_for_result`), and
- repeats the comparison from the block alone when a submission is processed (:func:`check_block`).

The checks catch honest mistakes: a stale task definition, another dataset version, a filtered or truncated
cohort. They do not prove that a result is genuine, because every number in the hosted file is public. For
the same reason no digest of a cohort or of its labels is stored anywhere: it could be copied into a
submission just as easily.

``meds_summary_stats.cohort`` is an optional dependency (the ``cohort_stats`` extra; Python 3.12+), imported
only by the functions that extract or compare.
"""

import logging
import re
from importlib.resources import files
from pathlib import Path
from typing import Any

import meds

from ..datasets import DEMO_DATASETS, demo_name
from ..tasks import TASKS

logger = logging.getLogger(__name__)

COHORT_STATS_DIR_NAME = "cohort_stats"

# The block mirrors the layout of a stats document, so the same comparison policy applies to both. Leaves are
# listed by name: a block can carry nothing else (no free text, no further cells, no digest of a cohort).
_CELL_KEYS = frozenset({"n_samples", "n_subjects", "n_positive", "prevalence", "outcome_suppressed"})
_COUNT_KEYS = _CELL_KEYS | {"n_subjects_with_positive", "subject_prevalence", "n_null_labels"}
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_UNSAFE_CHARS_RE = re.compile(r"[^A-Za-z0-9._-]")


def default_cohort_stats_dir() -> Path | None:
    """The repository's ``cohort_stats`` directory, when MEDS-DEV runs from a checkout (an editable install).

    The stats files are not shipped in the package, so an installed MEDS-DEV has none and must be pointed at
    a checkout (``cohort_stats_dir=...``).

    Examples:
        >>> default_cohort_stats_dir().name
        'cohort_stats'
    """
    candidate = Path(str(files("MEDS_DEV"))).parents[1] / COHORT_STATS_DIR_NAME
    return candidate if candidate.is_dir() else None


def hosted_stats_fp(root: Path | str, dataset: str, dataset_version: str, task: str) -> Path:
    """Where the stats file of a dataset, dataset version and task belongs under ``root``.

    The layout is ``<root>/<dataset>/<dataset_version>/<task>.json``. ``dataset`` and ``task`` are MEDS-DEV
    names, and ``dataset`` is the name the result is recorded under: the demo name (``MIMIC-IV-demo``) for a
    demo build, whose ``dataset.json`` carries the full dataset's name and release. ``dataset_version`` is the
    ``dataset_version`` of the dataset's ``metadata/dataset.json``, with every character other than letters,
    digits, ``.``, ``_`` and ``-`` replaced by ``_`` (MEDS ETLs write versions such as ``2.2:0.4.0``, and a
    colon cannot be checked out on Windows).

    Examples:
        >>> hosted_stats_fp("cohort_stats", "MIMIC-IV", "3.1:0.4.0", "mortality/in_icu/first_24h").as_posix()
        'cohort_stats/MIMIC-IV/3.1_0.4.0/mortality/in_icu/first_24h.json'
        >>> fp = hosted_stats_fp("cohort_stats", "MIMIC-IV-demo", "2.2:0.4.0", "mortality/in_icu/first_24h")
        >>> fp.as_posix()
        'cohort_stats/MIMIC-IV-demo/2.2_0.4.0/mortality/in_icu/first_24h.json'
        >>> hosted_stats_fp("cohort_stats", "MIMIC-IV", "..", "mortality/in_icu/first_24h")
        Traceback (most recent call last):
            ...
        ValueError: Unsafe path component '..' in '..'
        >>> hosted_stats_fp("cohort_stats", "MIMIC-IV", "3.1", "../../secrets")
        Traceback (most recent call last):
            ...
        ValueError: Unsafe path component '..' in '../../secrets'
        >>> hosted_stats_fp("cohort_stats", "MIMIC-IV", "", "t")
        Traceback (most recent call last):
            ...
        ValueError: A stats file needs a dataset, a dataset version and a task to be placed.
    """
    if not all(isinstance(part, str) and part for part in (dataset, dataset_version, task)):
        raise ValueError("A stats file needs a dataset, a dataset version and a task to be placed.")
    path = Path(root)
    for part in (dataset, _UNSAFE_CHARS_RE.sub("_", dataset_version), task):
        for component in part.split("/"):
            if component in ("", ".", "..") or "\\" in component:
                raise ValueError(f"Unsafe path component {component!r} in {part!r}")
            path = path / component
    return path.with_name(path.name + ".json")


def compact_block(stats: dict[str, Any]) -> dict[str, Any]:
    """Reduces a stats document to the block a result carries.

    The block keeps the headline counts, the ``held_out`` cell, the dataset version and the sha256 of the task
    definition, at the paths they have in the stats document. The counts are already rounded and suppressed
    by ``meds_summary_stats.cohort``; nothing is computed here.

    Examples:
        >>> stats = {
        ...     "stats_schema_version": 1,
        ...     "dataset": {"dataset_name": "MIMIC-IV", "dataset_version": "3.1:0.4.0"},
        ...     "task": {"name": "mortality/in_icu/first_24h", "config_sha256": "ab" * 32},
        ...     "counts": {"n_samples": 1280, "n_subjects": 600, "n_positive": 130, "prevalence": 0.1016},
        ...     "splits": {"present": True, "by_split": {
        ...         "held_out": {"n_samples": 130, "n_subjects": 60, "n_positive": 15, "prevalence": 0.1154},
        ...         "train": {"n_samples": 1020, "n_subjects": 480, "n_positive": 100, "prevalence": 0.098},
        ...     }},
        ...     "time": {"by_year": {"2015": {"n_samples": 1280}}},
        ... }
        >>> block = compact_block(stats)
        >>> block["dataset"], block["task"] == {"config_sha256": "ab" * 32}
        ({'dataset_version': '3.1:0.4.0'}, True)
        >>> block["counts"]
        {'n_samples': 1280, 'n_subjects': 600, 'n_positive': 130, 'prevalence': 0.1016}
        >>> block["splits"]["by_split"]
        {'held_out': {'n_samples': 130, 'n_subjects': 60, 'n_positive': 15, 'prevalence': 0.1154}}

        A held-out split too small to report (it is pooled under ``<suppressed>``) is left out:

        >>> stats["splits"]["by_split"] = {"<suppressed>": {"n_keys": 3}}
        >>> "splits" in compact_block(stats)
        False
    """
    block: dict[str, Any] = {
        "dataset": {"dataset_version": stats["dataset"]["dataset_version"]},
        "task": {"config_sha256": stats["task"]["config_sha256"]},
        "counts": {k: v for k, v in stats["counts"].items() if k in _COUNT_KEYS},
    }
    held_out = ((stats.get("splits") or {}).get("by_split") or {}).get(meds.held_out_split)
    if held_out is not None:
        block["splits"] = {
            "by_split": {meds.held_out_split: {k: held_out[k] for k in held_out if k in _CELL_KEYS}}
        }
    return validate_block(block)


def validate_block(block: Any) -> dict[str, Any]:
    """Checks that a result's cohort block holds the expected aggregates and nothing else.

    Examples:
        >>> block = {"dataset": {"dataset_version": "3.1"}, "task": {"config_sha256": "ab" * 32},
        ...          "counts": {"n_samples": 1280, "n_subjects": 600, "outcome_suppressed": True}}
        >>> validate_block(block) is block
        True
        >>> validate_block({**block, "splits": {"by_split": {"held_out": {"n_subjects": 60}}}})["splits"]
        {'by_split': {'held_out': {'n_subjects': 60}}}
        >>> validate_block({**block, "subject_ids": [1, 2]})
        Traceback (most recent call last):
            ...
        ValueError: cohort_stats has unexpected keys ['subject_ids']; allowed: counts, dataset, splits, task.
        >>> validate_block({**block, "counts": {"n_samples": 1280, "label_digest": "ab" * 32}})
        Traceback (most recent call last):
            ...
        ValueError: cohort_stats.counts has unexpected keys ['label_digest']; allowed: ...
        >>> validate_block({**block, "counts": {"n_samples": "many"}})
        Traceback (most recent call last):
            ...
        ValueError: cohort_stats.counts.n_samples must be a number, not 'many'.
        >>> validate_block({**block, "task": {"config_sha256": "not a digest"}})
        Traceback (most recent call last):
            ...
        ValueError: cohort_stats.task.config_sha256 must be a sha256 hex digest.
        >>> validate_block({**block, "dataset": {"dataset_version": 3.1}})
        Traceback (most recent call last):
            ...
        ValueError: cohort_stats.dataset.dataset_version must be a non-empty string.
        >>> validate_block({**block, "splits": {"by_split": {"train": {"n_subjects": 480}}}})
        Traceback (most recent call last):
            ...
        ValueError: cohort_stats.splits.by_split has unexpected keys ['train']; allowed: held_out.
        >>> validate_block({"counts": {}})
        Traceback (most recent call last):
            ...
        ValueError: cohort_stats lacks ['dataset', 'task'].
        >>> validate_block([1])
        Traceback (most recent call last):
            ...
        ValueError: cohort_stats must be a JSON object.
    """

    def keys(
        obj: Any, where: str, allowed: set[str] | frozenset[str], required: tuple[str, ...] = ()
    ) -> None:
        if not isinstance(obj, dict):
            raise ValueError(f"{where} must be a JSON object.")
        if extra := sorted(set(obj) - set(allowed)):
            raise ValueError(f"{where} has unexpected keys {extra}; allowed: {', '.join(sorted(allowed))}.")
        if missing := [k for k in required if k not in obj]:
            raise ValueError(f"{where} lacks {missing}.")

    def cell(obj: Any, where: str, allowed: frozenset[str]) -> None:
        keys(obj, where, allowed)
        for k, v in obj.items():
            if k == "outcome_suppressed":
                if not isinstance(v, bool):
                    raise ValueError(f"{where}.{k} must be true or false, not {v!r}.")
            elif isinstance(v, bool) or not isinstance(v, int | float) or v < 0:
                raise ValueError(f"{where}.{k} must be a number, not {v!r}.")

    name = "cohort_stats"
    keys(block, name, {"dataset", "task", "counts", "splits"}, required=("dataset", "task", "counts"))
    keys(block["dataset"], f"{name}.dataset", {"dataset_version"}, required=("dataset_version",))
    if not isinstance(block["dataset"]["dataset_version"], str) or not block["dataset"]["dataset_version"]:
        raise ValueError(f"{name}.dataset.dataset_version must be a non-empty string.")
    keys(block["task"], f"{name}.task", {"config_sha256"}, required=("config_sha256",))
    digest = block["task"]["config_sha256"]
    if not isinstance(digest, str) or not _SHA256_RE.match(digest):
        raise ValueError(f"{name}.task.config_sha256 must be a sha256 hex digest.")
    cell(block["counts"], f"{name}.counts", _COUNT_KEYS)
    if "splits" in block:
        keys(block["splits"], f"{name}.splits", {"by_split"}, required=("by_split",))
        keys(block["splits"]["by_split"], f"{name}.splits.by_split", {meds.held_out_split})
        for split, split_cell in block["splits"]["by_split"].items():
            cell(split_cell, f"{name}.splits.by_split.{split}", _CELL_KEYS)
    return block


def _project(doc: Any, like: Any) -> Any:
    """The part of ``doc`` at the paths ``like`` has.

    Examples:
        >>> _project({"a": {"b": 1, "c": 2}, "d": 3, "e": 4}, {"a": {"b": 0, "z": 0}, "d": 0})
        {'a': {'b': 1}, 'd': 3}
    """
    if not isinstance(like, dict) or not isinstance(doc, dict):
        return doc
    return {k: _project(doc[k], v) for k, v in like.items() if k in doc}


def _other_build_hint(root: Path | str, dataset: str, version: str, task: str) -> str:
    """A hint when no file is hosted for ``dataset`` but one is for the same release of its other build.

    A demo build records the full dataset's name and release, so a demo result recorded under the full
    dataset's name (or the reverse) looks up the wrong file, or none.

    Examples:
        >>> import tempfile
        >>> with tempfile.TemporaryDirectory() as d:
        ...     fp = hosted_stats_fp(d, "MIMIC-IV-demo", "2.2:0.4.0", "t")
        ...     fp.parent.mkdir(parents=True)
        ...     _ = fp.write_text("{}")
        ...     print(_other_build_hint(d, "MIMIC-IV", "2.2:0.4.0", "t"))
        ...     print(repr(_other_build_hint(d, "MIMIC-IV", "3.1:0.4.0", "t")))
        ...     print(repr(_other_build_hint(d, "INSPECT", "2.2:0.4.0", "t")))
         Stats for this release are hosted for MIMIC-IV-demo: if the result is from the demo build, name its
         dataset MIMIC-IV-demo.
        ''
        ''
        >>> with tempfile.TemporaryDirectory() as d:
        ...     fp = hosted_stats_fp(d, "MIMIC-IV", "2.2:0.4.0", "t")
        ...     fp.parent.mkdir(parents=True)
        ...     _ = fp.write_text("{}")
        ...     print(_other_build_hint(d, "MIMIC-IV-demo", "2.2:0.4.0", "t"))
         Stats for this release are hosted for MIMIC-IV: if the result is from the full dataset, name its
         dataset MIMIC-IV.
    """
    if dataset in DEMO_DATASETS:
        other, build = DEMO_DATASETS[dataset], "the full dataset"
    elif demo_name(dataset) in DEMO_DATASETS:
        other, build = demo_name(dataset), "the demo build"
    else:
        return ""
    if not hosted_stats_fp(root, other, version, task).is_file():
        return ""
    return (
        f" Stats for this release are hosted for {other}: if the result is from {build}, name its dataset "
        f"{other}."
    )


def _cohort_stats() -> Any:
    """Imports ``meds_summary_stats.cohort``, with an install hint if it is missing."""
    try:
        from meds_summary_stats import cohort
    except ImportError as e:
        raise ImportError(
            "Cohort checks need meds_summary_stats with its cohort module (Python 3.12+): "
            "pip install 'MEDS-DEV[cohort_stats]' (in a MEDS-DEV checkout: uv sync --extra cohort_stats)."
        ) from e
    return cohort


def _failures(report: Any) -> str:
    """One line per failing finding of a comparison report (aggregates only)."""
    lines = [
        f"  {f.path}: expected {f.baseline!r}, got {f.current!r}" + (f" ({f.message})" if f.message else "")
        for f in report.findings
        if str(f.severity) == "error"
    ]
    return "\n".join(lines) or "  (see the comparison report)"


def cohort_block_for_result(
    dataset: str,
    task: str,
    labels_dir: Path | str,
    dataset_dir: Path | str,
    cohort_stats_dir: Path | str | None = None,
    dataset_version: str | None = None,
) -> dict[str, Any]:
    """Extracts the stats of a submitter's cohort, compares them with the hosted file, and returns the block.

    Args:
        dataset: The MEDS-DEV dataset name, or its demo name (``MIMIC-IV-demo``) for a demo build.
        task: The MEDS-DEV task name; its registered criteria file gives ``task.config_sha256``.
        labels_dir: The task's label directory as ``meds-dev-task`` wrote it (all splits). The split of each
            sample is read from the dataset, so the ``held_out`` cell is the cohort a result is evaluated on.
        dataset_dir: The MEDS dataset the labels were extracted from.
        cohort_stats_dir: The directory of hosted stats files; the checkout's ``cohort_stats`` by default.
        dataset_version: Overrides the ``dataset_version`` of the dataset's ``metadata/dataset.json``.

    Returns:
        The compact block (see :func:`compact_block`). If no stats file is hosted for this dataset version and
        task, the block is returned unchecked and a warning is logged.

    Raises:
        ValueError: The cohort does not match the hosted stats file.
    """
    mcs = _cohort_stats()
    stats = mcs.extract_cohort_stats(
        labels_dir,
        dataset_dir,
        dataset_version=dataset_version,
        task_config=TASKS[task]["criteria_fp"],
        task_name=task,
    )
    root = Path(cohort_stats_dir) if cohort_stats_dir else default_cohort_stats_dir()
    version = stats["dataset"]["dataset_version"]
    hosted_fp = hosted_stats_fp(root, dataset, version, task) if root else None
    if hosted_fp is None or not hosted_fp.is_file():
        where = f"at {hosted_fp}" if hosted_fp else "(no cohort_stats directory; pass cohort_stats_dir)"
        hint = _other_build_hint(root, dataset, version, task) if root else ""
        logger.warning(
            f"No hosted cohort stats for {dataset} {version} {task} {where}: the cohort was not checked."
            + hint
        )
        return compact_block(stats)

    report = mcs.compare_cohort_stats(mcs.read_cohort_stats(hosted_fp), stats)
    if report.failed:
        raise ValueError(
            f"The cohort does not match the hosted cohort stats ({hosted_fp}):\n{_failures(report)}\n"
            "Check the task definition (is MEDS-DEV up to date?), the dataset version and that the labels "
            "are complete. If the cohort is right, the hosted file may need to be regenerated."
        )
    logger.info(f"The cohort matches the hosted cohort stats ({hosted_fp}): {report.status}.")
    return compact_block(stats)


def check_block(
    block: dict[str, Any], dataset: str, task: str, cohort_stats_dir: Path | str | None
) -> str | None:
    """Compares a result's cohort block with the hosted stats file of its dataset version.

    Returns:
        ``None`` if the block matches the hosted file, else a flag for a maintainer: there is no hosted file
        to compare with, or the comparison could not run. A flag does not reject the submission.

    Raises:
        ValueError: The block does not match the hosted stats file.

    Examples:
        >>> block = {"dataset": {"dataset_version": "3.1"}, "task": {"config_sha256": "ab" * 32},
        ...          "counts": {"n_samples": 1280, "n_subjects": 600}}
        >>> check_block(block, "MIMIC-IV", "mortality/in_icu/first_24h", None)
        'no cohort_stats directory was given; the cohort block was not checked.'
        >>> import tempfile
        >>> with tempfile.TemporaryDirectory() as d:
        ...     check_block(block, "MIMIC-IV", "mortality/in_icu/first_24h", d)
        'no cohort stats are hosted for MIMIC-IV 3.1 mortality/in_icu/first_24h; the cohort block was not
         checked.'
    """
    validate_block(block)
    if cohort_stats_dir is None:
        return "no cohort_stats directory was given; the cohort block was not checked."
    version = block["dataset"]["dataset_version"]
    hosted_fp = hosted_stats_fp(cohort_stats_dir, dataset, version, task)
    if not hosted_fp.is_file():
        return (
            f"no cohort stats are hosted for {dataset} {version} {task}; the cohort block was not checked."
            + _other_build_hint(cohort_stats_dir, dataset, version, task)
        )
    try:
        mcs = _cohort_stats()
    except ImportError:
        return "meds_summary_stats.cohort is not installed; the cohort block was not checked."

    report = mcs.compare_cohort_stats(_project(mcs.read_cohort_stats(hosted_fp), block), block)
    if report.failed:
        raise ValueError(
            f"The cohort block of the result for ({dataset}, {task}) does not match the hosted cohort stats "
            f"for dataset version {version}:\n{_failures(report)}"
        )
    return None
