import dataclasses
import datetime
import json
import logging
import math
from importlib.resources import files
from pathlib import Path
from typing import Any

from .. import __version__
from ..datasets import DATASETS, DEMO_DATASETS
from ..models import MODELS
from ..tasks import TASKS

logger = logging.getLogger(__name__)


def _sanitize_nan_inf(obj: Any) -> Any:
    """Recursively replace ``NaN``, ``+inf``, and ``-inf`` floats with ``None``.

    ``NaN`` is not valid JSON (RFC 8259). ``meds-eval`` and other upstream tools sometimes
    emit metrics with ``NaN`` for degenerate edge cases (e.g., AUROC when all labels share a class).
    Replacing with ``None`` keeps the JSON valid while preserving the "metric is undefined" signal.
    String values containing the literal word "NaN" are left alone — only float values are touched.

    Examples:
        >>> _sanitize_nan_inf({"a": float("nan"), "b": [1.0, float("inf"), -float("inf")]})
        {'a': None, 'b': [1.0, None, None]}
        >>> _sanitize_nan_inf(0.5)
        0.5
        >>> _sanitize_nan_inf({"x": "NaN"})
        {'x': 'NaN'}
        >>> _sanitize_nan_inf({"nested": {"deep": {"v": float("nan")}}})
        {'nested': {'deep': {'v': None}}}
        >>> _sanitize_nan_inf([float("nan"), {"a": float("inf")}])
        [None, {'a': None}]

    Tuples are recursed into as well (and preserved as tuples). In practice ``self.result`` is
    always JSON-decoded, so tuples never appear there, but this keeps the helper correct for any
    caller that hands it a tuple:

        >>> _sanitize_nan_inf((1.0, float("nan"), (float("inf"), 2.0)))
        (1.0, None, (None, 2.0))
    """
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    if isinstance(obj, dict):
        return {k: _sanitize_nan_inf(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_nan_inf(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(_sanitize_nan_inf(v) for v in obj)
    return obj


def _is_future(dt: datetime.datetime) -> bool:
    """Checks if a datetime (either aware or naive and assumed to be UTC) is in the future.

    Args:
        dt: The datetime to check. If naive, it is assumed to be UTC and a warning will be logged.

    Returns:
        True if the datetime is in the future, False otherwise.

    Examples:
        >>> _is_future(datetime.datetime(2021, 9, 1, 12, 0, 0))
        False
        >>> _is_future(datetime.datetime(2021, 9, 1, 12, 0, 0, tzinfo=datetime.timezone.utc))
        False
        >>> _is_future(datetime.datetime.now() + datetime.timedelta(days=1))
        True
        >>> _is_future(datetime.datetime.today() + datetime.timedelta(days=1))
        True
    """

    is_aware = (dt.tzinfo is not None) and (dt.tzinfo.utcoffset(dt) is not None)
    if is_aware:
        return dt > datetime.datetime.now(dt.tzinfo)
    else:
        logger.warning("Naive datetime detected. Assuming UTC.")
        return dt > datetime.datetime.now(datetime.UTC).replace(tzinfo=None)


@dataclasses.dataclass
class Result:
    """The schema for a MEDS-DEV experimental result.

    Args:
        dataset: The name of the dataset; for a result of a dataset's demo build, its demo name
            (``MIMIC-IV-demo``, see :func:`MEDS_DEV.datasets.demo_name`).
        task: The name of the task.
        model: The name of the model.
        timestamp: The time the experiment was run.
        result: The result of the experiment.
        version: The version of the MEDS-DEV package used to generate the result. If this is set to the
            current package version, the dataset, task, and model names will be validated to ensure they are
            supported by the current version of the package.
        cohort_stats: Optional rounded, privacy-protected aggregates of the cohort the result was computed
            on (see :mod:`MEDS_DEV.results.cohort_stats`). Left out of the JSON file when it is not set.
        compute: Optional time and peak memory of the jobs that ran the model, as the job scheduler accounted
            them (see :mod:`MEDS_DEV.results.compute`). Left out of the JSON file when it is not set.
        status: Optional booleans ``unsupported``, ``failed`` and ``converged``, for a run that did not simply
            succeed (see :mod:`MEDS_DEV.results.status`). Left out of the JSON file when it is not set.
        evaluation_subset: Optional counts of the subset of the held-out split the metrics were computed on,
            when the model was run on a test subset (see :mod:`MEDS_DEV.evaluation.subset`): ``selection``
            (``balanced`` or ``stratified``), ``seed``, ``n_samples``, ``n_positive``, ``of_n_samples`` and
            ``of_n_positive``. Left out of the JSON file for a result on the whole held-out split.
        submission: Optional ``reason`` (``new``, ``reproduction``, ``hardware`` or ``correction``) and
            public ``notes`` on why the result was submitted (see :mod:`MEDS_DEV.results.submission`); written
            by ``meds-dev-submit``. Left out of the JSON file when it is not set.

    Examples:
        >>> result = Result(
        ...     dataset="MIMIC-IV", task="mortality/in_icu/first_24h", model="random_predictor",
        ...     timestamp=datetime.datetime(2021, 9, 1, 12, 0, 0), result={'accuracy': 0.5}, version='foo'
        ... )
        >>> result.dataset
        'MIMIC-IV'
        >>> result.task
        'mortality/in_icu/first_24h'
        >>> result.model
        'random_predictor'
        >>> result.timestamp
        datetime.datetime(2021, 9, 1, 12, 0)
        >>> result.result
        {'accuracy': 0.5}
        >>> result.version
        'foo'

        The result can also be written to and read from a JSON file; directories will be created as needed:

        >>> import tempfile
        >>> with tempfile.TemporaryDirectory() as d:
        ...     fp = Path(d) / "foo" / "result.json"
        ...     result.to_json(fp)
        ...     result2 = Result.from_json(fp)
        >>> result == result2
        True

        Reading from an erroneous or nonexistent file will raise an error:

        >>> with tempfile.TemporaryDirectory() as d:
        ...     Result.from_json(Path(d) / "nonexistent.json")
        Traceback (most recent call last):
            ...
        FileNotFoundError: /tmp/tmp.../nonexistent.json does not exist.
        >>> with tempfile.TemporaryDirectory() as d:
        ...     Result.from_json(d)
        Traceback (most recent call last):
            ...
        ValueError: /tmp/tmp... is not a file.
        >>> with tempfile.NamedTemporaryFile(suffix=".json") as fp:
        ...     fp.write(b"not JSON")
        ...     Result.from_json(fp.name)
        Traceback (most recent call last):
            ...
        ValueError: Could not read result from ...

        You can overwrite an existing file if and only if you set `do_overwrite=True`:

        >>> with tempfile.NamedTemporaryFile(suffix=".json") as fp:
        ...     result.to_json(Path(fp.name), do_overwrite=True)
        ...     result2 = Result.from_json(Path(fp.name))
        >>> result == result2
        True
        >>> with tempfile.NamedTemporaryFile(suffix=".json") as fp:
        ...     result.to_json(Path(fp.name), do_overwrite=False)
        Traceback (most recent call last):
            ...
        FileExistsError: /tmp/tmp...json already exists. Set do_overwrite=True to overwrite.

        Though attempting to overwrite a directory will always raise an error:

        >>> with tempfile.TemporaryDirectory() as d:
        ...     result.to_json(Path(d), do_overwrite=True)
        Traceback (most recent call last):
            ...
        ValueError: /tmp/tmp... is not a file.

        If you don't specify a version, the current package version will be used:

        >>> from MEDS_DEV import __version__ as MEDS_DEV_version
        >>> result = Result(
        ...     dataset="MIMIC-IV", task="mortality/in_icu/first_24h", model="random_predictor",
        ...     timestamp=datetime.datetime(2021, 9, 1, 12, 0, 0), result={'accuracy': 0.5}
        ... )
        >>> result.version == MEDS_DEV_version
        True

        If a current version is used, the result will be validated to ensure the dataset, task, and model
        are supported by the current version of the package:

        >>> result = Result(
        ...     dataset="not supported", task="mortality/in_icu/first_24h", model="random_predictor",
        ...     timestamp=datetime.datetime(2021, 9, 1, 12, 0, 0), result={'accuracy': 0.5}, version='foo'
        ... )
        >>> result.dataset
        'not supported'
        >>> result.version
        'foo'
        >>> Result(
        ...     dataset="not supported", task="mortality/in_icu/first_24h", model="random_predictor",
        ...     timestamp=datetime.datetime(2021, 9, 1, 12, 0, 0), result={'accuracy': 0.5}
        ... )
        Traceback (most recent call last):
            ...
        ValueError: Unknown dataset: not supported. For a current version, options are: ...
        >>> Result(
        ...     dataset="MIMIC-IV", task="not supported", model="random_predictor",
        ...     timestamp=datetime.datetime(2021, 9, 1, 12, 0, 0), result={'accuracy': 0.5}
        ... )
        Traceback (most recent call last):
            ...
        ValueError: Unknown task: not supported. For a current version, options are: ...
        >>> Result(
        ...     dataset="MIMIC-IV", task="mortality/in_icu/first_24h", model="not supported",
        ...     timestamp=datetime.datetime(2021, 9, 1, 12, 0, 0), result={'accuracy': 0.5},
        ...     version=MEDS_DEV_version
        ... )
        Traceback (most recent call last):
            ...
        ValueError: Unknown model: not supported. For a current version, options are: ...

        Version-independent results will still be validated for core typing, json serializability, and other
        expectations:

        >>> now = datetime.datetime.now()
        >>> Result(dataset=1, task="t", model="m", timestamp=now, result={}, version="v")
        Traceback (most recent call last):
            ...
        TypeError: dataset must be a string, not <class 'int'>
        >>> Result(dataset="d", task=1, model="m", timestamp=now, result={}, version="v")
        Traceback (most recent call last):
            ...
        TypeError: task must be a string, not <class 'int'>
        >>> Result(dataset="d", task="t", model=1, timestamp=now, result={}, version="v")
        Traceback (most recent call last):
            ...
        TypeError: model must be a string, not <class 'int'>
        >>> Result(dataset="d", task="t", model="m", timestamp="baz", result={}, version="v")
        Traceback (most recent call last):
            ...
        TypeError: timestamp must be a datetime object, not <class 'str'>
        >>> Result(dataset="d", task="t", model="m", timestamp=now, result=1, version="v")
        Traceback (most recent call last):
            ...
        TypeError: result must be a dictionary, not <class 'int'>
        >>> Result(dataset="d", task="t", model="m", timestamp=now, result={}, version=1)
        Traceback (most recent call last):
            ...
        TypeError: version must be a string, not <class 'int'>
        >>> future_date = now + datetime.timedelta(days=1)
        >>> Result(dataset="d", task="t", model="m", timestamp=future_date, result={}, version="v")
        Traceback (most recent call last):
            ...
        ValueError: timestamp must be in the past, not ...
        >>> non_serializable = {"foo": lambda x: x}
        >>> Result(
        ...     dataset="d", task="t", model="m", timestamp=now, result=non_serializable,
        ...     version="v"
        ... )
        Traceback (most recent call last):
            ...
        ValueError: Result must be JSON serializable! Got ...

        ``NaN`` and infinite floats in metrics are not valid JSON. ``Result`` silently rewrites
        them to ``None`` so the on-disk JSON is always parseable by strict consumers (#239):

        >>> nan_result = Result(
        ...     dataset="d", task="t", model="m", timestamp=now,
        ...     result={"auc": float("nan"), "acc": 0.5, "x": float("inf")}, version="v",
        ... )
        >>> nan_result.result
        {'auc': None, 'acc': 0.5, 'x': None}
        >>> with tempfile.NamedTemporaryFile(suffix=".json") as fp:
        ...     nan_result.to_json(Path(fp.name), do_overwrite=True)
        ...     # The on-disk JSON is strict (no bare NaN tokens):
        ...     "NaN" in Path(fp.name).read_text()
        ...     "null" in Path(fp.name).read_text()
        False
        True

        Legacy result files containing bare ``NaN`` tokens (which historical pre-#239 ``to_json``
        could emit) are still readable; the sanitizer rewrites them on load:

        >>> legacy = (
        ...     '{"dataset": "d", "task": "t", "model": "m", '
        ...     '"timestamp": "2021-09-01T12:00:00", '
        ...     '"result": {"auc": NaN}, "version": "v"}'
        ... )
        >>> with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as fp:
        ...     _ = fp.write(legacy)
        ...     legacy_fp = Path(fp.name)
        >>> Result.from_json(legacy_fp).result
        {'auc': None}
        >>> legacy_fp.unlink()

        A result may carry a cohort block. It round-trips through JSON, and it may hold only the expected
        aggregates:

        >>> block = {"dataset": {"dataset_version": "3.1"}, "task": {"config_sha256": "ab" * 32},
        ...          "counts": {"n_samples": 1280, "n_subjects": 600, "n_positive": 130}}
        >>> with_cohort = Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...                      cohort_stats=block)
        >>> with tempfile.TemporaryDirectory() as d:
        ...     with_cohort.to_json(Path(d) / "result.json")
        ...     Result.from_json(Path(d) / "result.json") == with_cohort
        True
        >>> Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...        cohort_stats={**block, "subject_ids": [1, 2]})
        Traceback (most recent call last):
            ...
        ValueError: cohort_stats has unexpected keys ['subject_ids']; allowed: counts, dataset, splits, task.

        A result may also carry the time and peak memory of the jobs that ran the model:

        >>> jobs = {"jobs": {"run": {"wall_seconds": 5400, "peak_memory_bytes": 31744000000,
        ...                          "source": "scheduler"}}}
        >>> with_compute = Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...                       compute=jobs)
        >>> with tempfile.TemporaryDirectory() as d:
        ...     with_compute.to_json(Path(d) / "result.json")
        ...     Result.from_json(Path(d) / "result.json") == with_compute
        True
        >>> Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...        compute={"jobs": {"run": {"wall_seconds": 1, "hostname": "node7", "source": "scheduler"}}})
        Traceback (most recent call last):
            ...
        ValueError: compute.jobs.run has unexpected keys ['hostname']; allowed: ...

        A run that did not simply succeed says so; a failed one has no metrics:

        >>> failed = Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...                 status={"failed": True}, compute=jobs)
        >>> with tempfile.TemporaryDirectory() as d:
        ...     failed.to_json(Path(d) / "result.json")
        ...     Result.from_json(Path(d) / "result.json").status
        {'failed': True}

        A result computed on a subset of the held-out split says so, with aggregate counts only:

        >>> subset = {"selection": "balanced", "seed": 0, "n_samples": 40, "n_positive": 20,
        ...           "of_n_samples": 5123, "of_n_positive": 412}
        >>> on_subset = Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...                    evaluation_subset=subset)
        >>> with tempfile.TemporaryDirectory() as d:
        ...     on_subset.to_json(Path(d) / "result.json")
        ...     Result.from_json(Path(d) / "result.json") == on_subset
        True
        >>> Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...        evaluation_subset={**subset, "subject_ids": [1, 2]})
        Traceback (most recent call last):
            ...
        ValueError: evaluation_subset has unexpected keys ['subject_ids']; allowed: ...

        Without one, the JSON file has no ``cohort_stats`` key, as before:

        >>> with tempfile.TemporaryDirectory() as d:
        ...     nan_result.to_json(Path(d) / "result.json")
        ...     text = (Path(d) / "result.json").read_text()
        ...     "cohort_stats" in text, "evaluation_subset" in text
        (False, False)
    """

    dataset: str
    task: str
    model: str
    timestamp: datetime.datetime
    result: dict[str, Any]

    version: str = __version__
    cohort_stats: dict[str, Any] | None = None
    compute: dict[str, Any] | None = None
    status: dict[str, Any] | None = None
    evaluation_subset: dict[str, Any] | None = None
    submission: dict[str, Any] | None = None

    def __post_init__(self):
        if not isinstance(self.timestamp, datetime.datetime):
            raise TypeError(f"timestamp must be a datetime object, not {type(self.timestamp)}")
        if not isinstance(self.result, dict):
            raise TypeError(f"result must be a dictionary, not {type(self.result)}")
        for k in ("dataset", "task", "model", "version"):
            if not isinstance(getattr(self, k), str):
                raise TypeError(f"{k} must be a string, not {type(getattr(self, k))}")

        if _is_future(self.timestamp):
            raise ValueError(f"timestamp must be in the past, not {self.timestamp}")

        # Replace NaN/Inf with None *before* the serializability check so the in-memory result
        # always round-trips through strict JSON. ``allow_nan=False`` then guarantees we never
        # emit non-standard JSON, even if a future caller reaches in and reintroduces a NaN.
        self.result = _sanitize_nan_inf(self.result)
        try:
            json.dumps(self.result, allow_nan=False)
        except Exception as e:
            raise ValueError(f"Result must be JSON serializable! Got {self.result}") from e

        if self.cohort_stats is not None:
            from .cohort_stats import validate_block

            validate_block(self.cohort_stats)

        if self.compute is not None:
            from .compute import validate_compute

            validate_compute(self.compute)

        if self.status is not None:
            from .status import validate_status

            validate_status(self.status, self.result)

        if self.evaluation_subset is not None:
            from ..evaluation.subset import validate_subset_block

            validate_subset_block(self.evaluation_subset)

        if self.submission is not None:
            from .submission import validate_submission_block

            validate_submission_block(self.submission)

        if self.version == __version__:
            if self.dataset not in DATASETS and self.dataset not in DEMO_DATASETS:
                raise ValueError(
                    f"Unknown dataset: {self.dataset}. For a current version, options are: {list(DATASETS)}, "
                    f"or for a demo build: {list(DEMO_DATASETS)}"
                )
            if self.task not in TASKS:
                raise ValueError(
                    f"Unknown task: {self.task}. For a current version, options are: {list(TASKS)}"
                )
            if self.model not in MODELS:
                raise ValueError(
                    f"Unknown model: {self.model}. For a current version, options are: {list(MODELS)}"
                )
        else:
            logger.warning(
                f"Result version mismatch: {self.version} != {__version__}.\n"
                "Assuming this is a historical result and not validating dataset, task, and model names."
            )

    def to_dict(self) -> dict[str, Any]:
        """The result as the plain dict written to its JSON file: an ISO timestamp, and no unset blocks.

        Examples:
            >>> Result(dataset="d", task="t", model="m", timestamp=datetime.datetime(2021, 9, 1, 12, 0),
            ...        result={"auroc": float("nan")}, version="v").to_dict()
            {'dataset': 'd', 'task': 't', 'model': 'm', 'timestamp': '2021-09-01T12:00:00',
             'result': {'auroc': None}, 'version': 'v'}
        """
        as_dict = dataclasses.asdict(self)
        as_dict["timestamp"] = self.timestamp.isoformat()
        for optional in ("cohort_stats", "compute", "status", "evaluation_subset", "submission"):
            if as_dict[optional] is None:
                del as_dict[optional]
        return as_dict

    def to_json(self, fp: Path | str, do_overwrite: bool = False):
        """Write the result to a JSON file."""

        if isinstance(fp, str):
            fp = Path(fp)

        if fp.exists():
            if not fp.is_file():
                raise ValueError(f"{fp} is not a file.")
            if not do_overwrite:
                raise FileExistsError(f"{fp} already exists. Set do_overwrite=True to overwrite.")
            fp.unlink()
        else:
            fp.parent.mkdir(parents=True, exist_ok=True)

        as_dict = self.to_dict()

        try:
            fp.write_text(json.dumps(as_dict, allow_nan=False))
        except Exception as e:  # pragma: no cover
            raise ValueError(f"Could not write result to {fp}") from e

    @classmethod
    def from_dict(cls, as_dict: dict[str, Any]) -> "Result":
        """Build a :class:`Result` from a plain dict, handling timestamp deserialization.

        Use this when you already have the dict in hand (e.g., from parsing an issue body — see
        :func:`MEDS_DEV.web.process_submission.extract_result_dict_from_issue_body`). For reading
        from a file, use :meth:`from_json`.

        Examples:
            Timestamps may be ISO-formatted strings; they get converted to ``datetime`` objects:

            >>> Result.from_dict({
            ...     "dataset": "MIMIC-IV", "task": "mortality/in_icu/first_24h",
            ...     "model": "random_predictor", "timestamp": "2021-09-01T12:00:00",
            ...     "result": {"acc": 0.5}, "version": "v",
            ... }).timestamp
            datetime.datetime(2021, 9, 1, 12, 0)

            Already-aware ``datetime`` objects pass through:

            >>> ts = datetime.datetime(2021, 9, 1, 12, 0, 0)
            >>> Result.from_dict({
            ...     "dataset": "d", "task": "t", "model": "m", "timestamp": ts,
            ...     "result": {}, "version": "v",
            ... }).timestamp is ts
            True
        """
        as_dict = dict(as_dict)
        ts = as_dict.get("timestamp")
        if isinstance(ts, str):
            as_dict["timestamp"] = datetime.datetime.fromisoformat(ts)
        return cls(**as_dict)

    @classmethod
    def from_json(cls, fp: Path | str) -> "Result":
        """Read a result from a JSON file."""

        if isinstance(fp, str):
            fp = Path(fp)

        if not fp.exists():
            raise FileNotFoundError(f"{fp} does not exist.")
        if not fp.is_file():
            raise ValueError(f"{fp} is not a file.")

        try:
            as_dict = json.loads(fp.read_text())
        except Exception as e:
            raise ValueError(f"Could not read result from {fp}") from e

        return cls.from_dict(as_dict)


PACK_YAML = files("MEDS_DEV.configs") / "_package_result.yaml"
VALIDATE_YAML = files("MEDS_DEV.configs") / "_validate_result.yaml"


__all__ = ["PACK_YAML", "VALIDATE_YAML", "Result"]
