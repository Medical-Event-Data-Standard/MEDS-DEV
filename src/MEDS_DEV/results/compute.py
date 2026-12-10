"""Compute a result's model used: time and peak memory, as the job scheduler accounted them.

A result may carry an optional ``compute`` block, for the website to show what each model costs. It holds
what the job scheduler (e.g. SLURM's ``sacct``) recorded for whole jobs, so it needs nothing from the model:

- ``jobs.run``: the job that ran the model for this task (its labels and every model step);
- ``jobs.shared``: when dataset-scoped steps such as pretraining ran once, in a job of their own, that job.

Each job has ``source: "scheduler"`` and, when known: ``wall_seconds`` (elapsed time), ``peak_memory_bytes``
(SLURM's MaxRSS), ``cpu_seconds`` (CPU time, SLURM's TotalCPU), and what the job was allocated: ``cpus``,
``gpus`` and ``gpu_type`` (e.g. ``a100``, when the cluster names its GPU types). No node or host names.
Runners that do not track jobs leave the block out.
"""

import re
from collections.abc import Mapping
from typing import Any

COMPUTE_JOBS = ("run", "shared")
JOB_FIELDS = frozenset(
    {"wall_seconds", "peak_memory_bytes", "cpu_seconds", "cpus", "gpus", "gpu_type", "source"}
)
_GPU_TYPE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$")
SOURCES = ("scheduler",)


def validate_compute(compute: Any) -> None:
    """Checks a result's ``compute`` block. Returns nothing; raises ``ValueError`` if it is malformed.

    Examples:
        >>> validate_compute({"jobs": {"run": {"wall_seconds": 5400, "peak_memory_bytes": 31744000000,
        ...                                    "cpu_seconds": 30000, "cpus": 8, "gpus": 1, "gpu_type": "a100",
        ...                                    "source": "scheduler"},
        ...                            "shared": {"wall_seconds": 86000, "source": "scheduler"}}})
        >>> validate_compute({"jobs": {"pretrain": {"wall_seconds": 1, "source": "scheduler"}}})
        Traceback (most recent call last):
            ...
        ValueError: compute.jobs: unknown job 'pretrain'; known: run, shared.
        >>> validate_compute({"jobs": {"run": {"wall_seconds": 1, "gpu": "A100", "source": "scheduler"}}})
        Traceback (most recent call last):
            ...
        ValueError: compute.jobs.run has unexpected keys ['gpu']; allowed: ...
        >>> validate_compute({"jobs": {"run": {"wall_seconds": 1}}})
        Traceback (most recent call last):
            ...
        ValueError: compute.jobs.run.source must be one of ('scheduler',), got None.
        >>> validate_compute({"jobs": {"run": {"gpu_type": "node7 (A100)", "source": "scheduler"}}})
        Traceback (most recent call last):
            ...
        ValueError: compute.jobs.run.gpu_type must be a short name such as 'a100'.
        >>> validate_compute({"jobs": {"run": {"wall_seconds": -1, "source": "scheduler"}}})
        Traceback (most recent call last):
            ...
        ValueError: compute.jobs.run.wall_seconds must be a non-negative number.
        >>> validate_compute({"jobs": {}, "cost_usd": 3})
        Traceback (most recent call last):
            ...
        ValueError: compute has unexpected keys ['cost_usd']; allowed: jobs.
    """
    if not isinstance(compute, Mapping):
        raise ValueError("compute must be a mapping.")
    if unknown := sorted(set(compute) - {"jobs"}):
        raise ValueError(f"compute has unexpected keys {unknown}; allowed: jobs.")
    jobs = compute.get("jobs", {})
    if not isinstance(jobs, Mapping):
        raise ValueError("compute.jobs must be a mapping of job name to record.")
    for name, record in jobs.items():
        if name not in COMPUTE_JOBS:
            raise ValueError(f"compute.jobs: unknown job {name!r}; known: {', '.join(COMPUTE_JOBS)}.")
        if not isinstance(record, Mapping):
            raise ValueError(f"compute.jobs.{name} must be a mapping.")
        if unknown := sorted(set(record) - JOB_FIELDS):
            allowed = ", ".join(sorted(JOB_FIELDS))
            raise ValueError(f"compute.jobs.{name} has unexpected keys {unknown}; allowed: {allowed}.")
        if record.get("source") not in SOURCES:
            got = record.get("source")
            raise ValueError(f"compute.jobs.{name}.source must be one of {SOURCES}, got {got!r}.")
        for key in ("wall_seconds", "peak_memory_bytes", "cpu_seconds", "cpus", "gpus"):
            v = record.get(key)
            if v is not None and (isinstance(v, bool) or not isinstance(v, int | float) or not v >= 0):
                raise ValueError(f"compute.jobs.{name}.{key} must be a non-negative number.")
        gpu_type = record.get("gpu_type")
        if gpu_type is not None and not (isinstance(gpu_type, str) and _GPU_TYPE_RE.match(gpu_type)):
            raise ValueError(f"compute.jobs.{name}.gpu_type must be a short name such as 'a100'.")
