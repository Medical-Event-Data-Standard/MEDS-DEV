import dataclasses
import datetime
import json
import logging
import math
from importlib.resources import files
from pathlib import Path
from typing import Any

from .. import __version__
from ..datasets import DATASETS
from ..models import MODELS
from ..tasks import TASKS
from .sections import (
    SCHEMA_VERSION,
    find_forbidden_keys,
    validate_compute,
    validate_draws,
    validate_training,
)

logger = logging.getLogger(__name__)

# Size caps for a serialized result. A large result may mean row-level data slipped in. A version 2 result
# carries more sections (and up to 1000 bootstrap draws per metric), so it gets a larger, still small, cap.
MAX_SIZE_KB = 1.5
MAX_SIZE_KB_V2 = 16.0


def max_size_kb(schema_version: str | None) -> float:
    """The size cap, in KB, of a result with this schema version.

    Examples:
        >>> max_size_kb(None), max_size_kb("2")
        (1.5, 16.0)
    """
    return MAX_SIZE_KB_V2 if schema_version == SCHEMA_VERSION else MAX_SIZE_KB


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
        dataset: The name of the dataset.
        task: The name of the task.
        model: The name of the model.
        timestamp: The time the experiment was run.
        result: The result of the experiment.
        version: The version of the MEDS-DEV package used to generate the result. If this is set to the
            current package version, the dataset, task, and model names will be validated to ensure they are
            supported by the current version of the package.
        schema_version: ``None`` for a version 1 result (only the fields above), ``"2"`` for a result that
            may also carry the sections below. See ``MEDS_DEV.results.sections`` for how they are built.
        model_identity: Digests identifying the model definition and each command's configuration and code.
        cohort: The identity and size of the evaluated cohort, from ``aces_cohort_stats``.
        compute: Time, memory, FLOPs and hardware per MEDS-DEV step, each record with its ``source``.
        training: Training status each step reported (converged, early stopped, ...).
        extras: Opt-in extras, such as top features. Absent unless asked for when packaging.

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

        A version 2 result carries optional sections. Sections left as ``None`` are not written, so a
        version 1 result is written exactly as before:

        >>> v2 = Result(
        ...     dataset="d", task="t", model="m", timestamp=now, result={"auc": 0.8}, version="v",
        ...     schema_version="2", cohort={"split": {"name": "held_out", "n_subjects": 185}},
        ...     compute={"steps": {"train": {"wall_seconds": 10.0, "source": "meds-dev"}}},
        ... )
        >>> with tempfile.TemporaryDirectory() as d:
        ...     v2.to_json(Path(d) / "r.json")
        ...     on_disk = json.loads((Path(d) / "r.json").read_text())
        ...     back = Result.from_json(Path(d) / "r.json")
        >>> sorted(on_disk)
        ['cohort', 'compute', 'dataset', 'model', 'result', 'schema_version', 'task', 'timestamp', 'version']
        >>> back == v2
        True
        >>> with tempfile.TemporaryDirectory() as d:
        ...     nan_result.to_json(Path(d) / "r.json")
        ...     sorted(json.loads((Path(d) / "r.json").read_text()))
        ['dataset', 'model', 'result', 'task', 'timestamp', 'version']

        Sections must be mappings, and version 2 results must not hold identifying keys anywhere:

        >>> Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...        schema_version="2", compute=[1])
        Traceback (most recent call last):
            ...
        TypeError: compute must be a dictionary or None, not <class 'list'>
        >>> Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...        schema_version="2", compute={"hardware": {"hostname": "node7"}})
        Traceback (most recent call last):
            ...
        ValueError: A version 2 result must not contain these keys: ['compute.hardware.hostname']
        >>> Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...        cohort={"split": {}})
        Traceback (most recent call last):
            ...
        ValueError: Sections ['cohort'] need schema_version='2'.
        >>> Result(dataset="d", task="t", model="m", timestamp=now, result={}, version="v",
        ...        schema_version="3")
        Traceback (most recent call last):
            ...
        ValueError: Unknown schema_version '3'; supported: None (version 1) or '2'.
    """

    dataset: str
    task: str
    model: str
    timestamp: datetime.datetime
    result: dict[str, Any]

    version: str = __version__

    schema_version: str | None = None
    model_identity: dict[str, Any] | None = None
    cohort: dict[str, Any] | None = None
    compute: dict[str, Any] | None = None
    training: dict[str, Any] | None = None
    extras: dict[str, Any] | None = None

    SECTIONS = ("model_identity", "cohort", "compute", "training", "extras")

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

        self._validate_sections()

        if self.version == __version__:
            if self.dataset not in DATASETS:
                raise ValueError(
                    f"Unknown dataset: {self.dataset}. For a current version, options are: {list(DATASETS)}"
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

    def _validate_sections(self):
        if self.schema_version not in (None, SCHEMA_VERSION):
            raise ValueError(
                f"Unknown schema_version {self.schema_version!r}; supported: None (version 1) or "
                f"{SCHEMA_VERSION!r}."
            )
        present = [k for k in self.SECTIONS if getattr(self, k) is not None]
        for k in present:
            if not isinstance(getattr(self, k), dict):
                raise TypeError(f"{k} must be a dictionary or None, not {type(getattr(self, k))}")
        if self.schema_version is None:
            if present:
                raise ValueError(f"Sections {present} need schema_version={SCHEMA_VERSION!r}.")
            return
        for k in present:
            setattr(self, k, _sanitize_nan_inf(getattr(self, k)))
            try:
                json.dumps(getattr(self, k), allow_nan=False)
            except Exception as e:
                raise ValueError(f"{k} must be JSON serializable! Got {getattr(self, k)}") from e
        if forbidden := find_forbidden_keys(self.as_dict()):
            raise ValueError(f"A version 2 result must not contain these keys: {forbidden}")
        validate_draws(self.result)
        validate_compute(self.compute)
        validate_training(self.training)

    def as_dict(self) -> dict[str, Any]:
        """The result as written to JSON: the timestamp as ISO text, unset sections left out."""
        as_dict = dataclasses.asdict(self)
        as_dict["timestamp"] = self.timestamp.isoformat()
        for k in ("schema_version", *self.SECTIONS):
            if as_dict[k] is None:
                del as_dict[k]
        return as_dict

    def size_kb(self) -> float:
        """The size of the result as `to_json` writes it, in KB."""
        return len(json.dumps(self.as_dict(), allow_nan=False).encode()) / 1024

    def check_size(self) -> None:
        """Raises ``ValueError`` if the result is over its schema version's size cap."""
        size, cap = self.size_kb(), max_size_kb(self.schema_version)
        if size > cap:
            raise ValueError(f"Result is too large ({size:.2f} KB > {cap} KB)")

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

        as_dict = self.as_dict()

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


__all__ = ["MAX_SIZE_KB", "MAX_SIZE_KB_V2", "PACK_YAML", "VALIDATE_YAML", "Result", "max_size_kb"]
