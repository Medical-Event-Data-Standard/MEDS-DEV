import copy
import dataclasses
from importlib.resources import files

from omegaconf import ListConfig, OmegaConf

from ..datasets import DATASETS
from ..utils import Metadata
from .templates import check_collisions, find_collections, materialize


@dataclasses.dataclass
class TaskMetadata(Metadata):
    """Task-specific metadata alterations.

    Args:
        supported_datasets: List of datasets that this task supports.
        predicate_codes: The standard codes a dataset-specific predicate (``???``) stands for: predicate name
            to vocabulary to codes. A dataset whose ``predicates.yaml`` has code rules needs no definition of
            such a predicate; see ``MEDS_DEV.tasks.templates``.

    Examples:
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}]) # doctest: +NORMALIZE_WHITESPACE
        TaskMetadata(description='foo',
                     contacts=[Contact(name='bar', email=None, github_username=None)],
                    links=None,
                    display_name=None,
                    supported_datasets=None)
        >>> TaskMetadata(
        ...     description="foo", contacts=[{"name": "bar"}], supported_datasets=[]
        ... ) # doctest: +NORMALIZE_WHITESPACE
        TaskMetadata(description='foo',
                     contacts=[Contact(name='bar', email=None, github_username=None)],
                     links=None,
                     display_name=None,
                     supported_datasets=[])
        >>> TaskMetadata(
        ...     description="foo", contacts=[{"name": "bar"}], supported_datasets=["MIMIC-IV"]
        ... ) # doctest: +NORMALIZE_WHITESPACE
        TaskMetadata(description='foo',
                     contacts=[Contact(name='bar', email=None, github_username=None)],
                     links=None,
                     display_name=None,
                     supported_datasets=['MIMIC-IV'])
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
        >>> TaskMetadata(
        ...     description="foo", contacts=[{"name": "bar"}],
        ...     predicate_codes={"icd10_m81": {"icd10cm": ["M81"], "icd9cm": ["733.0"]}},
        ... ).predicate_codes["icd10_m81"]["icd9cm"]
        ['733.0']
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}], predicate_codes={"a": ["M81"]})
        Traceback (most recent call last):
            ...
        ValueError: predicate_codes['a'] must map vocabularies to lists of codes. Got ['M81']
    """

    supported_datasets: list[str] | None = None
    predicate_codes: dict[str, dict[str, list[str]]] | None = dataclasses.field(default=None, repr=False)

    def __post_init__(self):
        super().__post_init__()

        for name, codes in (self.predicate_codes or {}).items():
            if not hasattr(codes, "values") or not all(
                isinstance(v, list | ListConfig) and all(isinstance(c, str) for c in v)
                for v in codes.values()
            ):
                raise ValueError(
                    f"predicate_codes[{name!r}] must map vocabularies to lists of codes. Got {codes}"
                )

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
        "collection": None,
    }

# The tasks that templates stand for (see `templates.py`); rows without a supported dataset are left out.
COLLECTIONS = find_collections(task_files)
check_collisions(task_files, COLLECTIONS)
for collection in COLLECTIONS.values():
    expanded = collection.tasks()
    paths = materialize(expanded)
    for task, cfg in expanded.items():
        TASKS[task] = {
            "criteria_fp": paths[task],
            "metadata": TaskMetadata(**copy.deepcopy(cfg["metadata"])),
            "collection": collection.name,
        }

__all__ = ["ACES_CFG_YAML", "CFG_YAML", "COLLECTIONS", "TASKS"]
