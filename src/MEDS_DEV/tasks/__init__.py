import dataclasses
from importlib.resources import files

from omegaconf import ListConfig, OmegaConf

from ..datasets import DATASETS
from ..utils import Metadata

#: The rule ids of the task leakage lint (``MEDS_DEV.tasks.leakage``). ``leakage_exceptions`` may name one of
#: them, or a family (``L4``) to cover all of its sub-kinds.
LEAKAGE_RULE_IDS = (
    "L0",
    "L1",
    "L2",
    "L3",
    "L4.gap",
    "L4.censor",
    "L4.trigger",
    "L4.constraint",
    "L5",
    "L6",
)
LEAKAGE_RULE_FAMILIES = ("L4",)


@dataclasses.dataclass
class TaskMetadata(Metadata):
    """Task-specific metadata alterations.

    Args:
        supported_datasets: List of datasets that this task supports.
        leakage_exceptions: Findings of the leakage lint (``meds-dev-lint-tasks``) that the task makes on
            purpose, e.g. a cohort chosen by a later event: a list of ``{rule: <id>, reason: <text>}``, where
            ``<id>`` is a rule (``L4.censor``) or a family of rules (``L4``, all of its sub-kinds). The lint
            reports a declared finding as ``info``.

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
        ...     leakage_exceptions=[{"rule": "L4.censor", "reason": "One year of follow-up, as the source"}],
        ... ).leakage_exceptions[0]["rule"]
        'L4.censor'
        >>> TaskMetadata(description="foo", contacts=[{"name": "bar"}], leakage_exceptions=[{"rule": "L9"}])
        Traceback (most recent call last):
            ...
        ValueError: leakage_exceptions[0] must be {rule: one of L0, L1, L2, L3, L4.gap, L4.censor, L4.trigger,
        L4.constraint, L5, L6, L4, reason: non-empty text}. Got {'rule': 'L9'}
    """

    supported_datasets: list[str] | None = None
    leakage_exceptions: list[dict] | None = dataclasses.field(default=None, repr=False)

    def __post_init__(self):
        super().__post_init__()

        for i, exc in enumerate(self.leakage_exceptions or []):
            if not (
                hasattr(exc, "get")
                and exc.get("rule") in LEAKAGE_RULE_IDS + LEAKAGE_RULE_FAMILIES
                and isinstance(exc.get("reason"), str)
                and exc.get("reason").strip()
                and set(exc.keys()) <= {"rule", "reason"}
            ):
                ids = ", ".join(LEAKAGE_RULE_IDS + LEAKAGE_RULE_FAMILIES)
                raise ValueError(
                    f"leakage_exceptions[{i}] must be {{rule: one of {ids}, reason: non-empty text}}. "
                    f"Got {exc}"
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
    }

__all__ = ["ACES_CFG_YAML", "CFG_YAML", "LEAKAGE_RULE_FAMILIES", "LEAKAGE_RULE_IDS", "TASKS"]
