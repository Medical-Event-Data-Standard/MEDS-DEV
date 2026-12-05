import dataclasses
import re
from importlib.resources import files

from omegaconf import ListConfig, OmegaConf

from ..datasets import DATASETS
from ..utils import Metadata

BENCHMARK_ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")


@dataclasses.dataclass
class TaskMetadata(Metadata):
    """Task-specific metadata alterations.

    Args:
        supported_datasets: List of datasets that this task supports.
        benchmarks: List of the benchmarks this task is part of, by benchmark id (lowercase letters, digits,
            ``-`` and ``_``; e.g. ``ehrshot``). The MEDS-DEV website defines the benchmarks and collects each
            one's tasks from this key.

    Examples:
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}]) # doctest: +NORMALIZE_WHITESPACE
        TaskMetadata(description='foo',
                     contacts=[Contact(name='bar', email=None, github_username=None)],
                    links=None,
                    supported_datasets=None,
                    benchmarks=None)
        >>> TaskMetadata(
        ...     description="foo", contacts=[{"name": "bar"}], supported_datasets=[]
        ... ) # doctest: +NORMALIZE_WHITESPACE
        TaskMetadata(description='foo',
                     contacts=[Contact(name='bar', email=None, github_username=None)],
                     links=None,
                     supported_datasets=[],
                     benchmarks=None)
        >>> TaskMetadata(
        ...     description="foo", contacts=[{"name": "bar"}], supported_datasets=["MIMIC-IV"]
        ... ) # doctest: +NORMALIZE_WHITESPACE
        TaskMetadata(description='foo',
                     contacts=[Contact(name='bar', email=None, github_username=None)],
                     links=None,
                     supported_datasets=['MIMIC-IV'],
                     benchmarks=None)
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}], supported_datasets=3)
        Traceback (most recent call last):
            ...
        ValueError: supported_datasets must be a list. Got <class 'int'>
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}], supported_datasets=[3])
        Traceback (most recent call last):
            ...
        ValueError: supported_datasets[0] must be a string. Got <class 'int'>
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}], supported_datasets=["_not_real"])
        Traceback (most recent call last):
            ...
        ValueError: supported_datasets[0] = '_not_real' is not a MEDS-DEV dataset. Valid datasets are: ...

        A task can be part of several benchmarks:

        >>> meta = TaskMetadata(description="foo", contacts=[{"name": "b"}], benchmarks=["ehrshot", "fomoh"])
        >>> meta.benchmarks
        ['ehrshot', 'fomoh']
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}], benchmarks="ehrshot")
        Traceback (most recent call last):
            ...
        ValueError: benchmarks must be a list. Got <class 'str'>
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}], benchmarks=["EHRSHOT"])
        Traceback (most recent call last):
            ...
        ValueError: benchmarks[0] = 'EHRSHOT' is not a valid benchmark id (lowercase, e.g. 'ehrshot')
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}], benchmarks=[3])
        Traceback (most recent call last):
            ...
        ValueError: benchmarks[0] = 3 is not a valid benchmark id (lowercase, e.g. 'ehrshot')
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}], benchmarks=["fomoh", "fomoh"])
        Traceback (most recent call last):
            ...
        ValueError: benchmarks[1] = 'fomoh' is listed more than once.
    """

    supported_datasets: list[str] | None = None
    benchmarks: list[str] | None = None

    def __post_init__(self):
        super().__post_init__()
        self._validate_supported_datasets()
        self._validate_benchmarks()

    def _validate_supported_datasets(self):
        if self.supported_datasets is None:
            return
        if not isinstance(self.supported_datasets, list | ListConfig):
            raise ValueError(f"supported_datasets must be a list. Got {type(self.supported_datasets)}")
        for i, dataset in enumerate(self.supported_datasets):
            if not isinstance(dataset, str):
                raise ValueError(f"supported_datasets[{i}] must be a string. Got {type(dataset)}")
            if dataset not in DATASETS:
                raise ValueError(
                    f"supported_datasets[{i}] = '{dataset}' is not a MEDS-DEV dataset. "
                    f"Valid datasets are: {', '.join(DATASETS.keys())}"
                )

    def _validate_benchmarks(self):
        if self.benchmarks is None:
            return
        if not isinstance(self.benchmarks, list | ListConfig):
            raise ValueError(f"benchmarks must be a list. Got {type(self.benchmarks)}")
        for i, benchmark in enumerate(self.benchmarks):
            if not isinstance(benchmark, str) or not BENCHMARK_ID_RE.fullmatch(benchmark):
                raise ValueError(
                    f"benchmarks[{i}] = {benchmark!r} is not a valid benchmark id (lowercase, e.g. 'ehrshot')"
                )
            if benchmark in self.benchmarks[:i]:
                raise ValueError(f"benchmarks[{i}] = {benchmark!r} is listed more than once.")


task_files = files("MEDS_DEV.tasks")
CFG_YAML = files("MEDS_DEV.configs") / "_extract_task.yaml"
ACES_CFG_YAML = files("MEDS_DEV.configs") / "_ACES_MD.yaml"

TASKS = {}
for path in task_files.glob("**/*.yaml"):
    task = path.relative_to(task_files).with_suffix("").as_posix()

    cfg = OmegaConf.load(path)
    metadata = TaskMetadata(**cfg.get("metadata")) if cfg.get("metadata", None) else None

    TASKS[task] = {
        "criteria_fp": path,
        "metadata": metadata,
    }

__all__ = ["ACES_CFG_YAML", "CFG_YAML", "TASKS"]
