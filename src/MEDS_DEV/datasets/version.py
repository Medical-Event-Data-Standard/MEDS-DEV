"""Check that a built dataset was made by the ETL version MEDS-DEV pins for it.

A dataset's predicates (``predicates.yaml``) are written for the ETL version pinned in its
``requirements.txt`` (e.g. ``CDSL-MEDS==0.2.0``). ETL releases rename codes, move events in time and add
codes, so a dataset built by another version can silently change a task's cohort or labels, and a result
computed on it is not comparable. Every MEDS ETL writes ``dataset_version`` as
``"<source release>:<ETL version>"`` in the dataset's ``metadata/dataset.json`` (e.g. ``"1.0.0:0.4.0"``);
this module compares the part after the last ``:`` with the pin, and fails on a mismatch unless the caller
allows it.
"""

import json
import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

PIN_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*==\s*([^\s;#]+)")
OVERRIDE = "allow_dataset_version_mismatch=true"


class DatasetVersionError(ValueError):
    """The built dataset's ETL version is not the one MEDS-DEV pins for it, or cannot be read."""


def pinned_etl(requirements: Path | None) -> tuple[str, str] | None:
    """The ``(package, version)`` of the first exact pin (``name==version``) in ``requirements``, if any.

    Examples:
        >>> with yaml_disk({"requirements.txt": "# a comment\\nCDSL-MEDS==0.2.0\\n"}) as d:
        ...     pinned_etl(d / "requirements.txt")
        ('CDSL-MEDS', '0.2.0')
        >>> with yaml_disk({"requirements.txt": "OMOP_MEDS>=0.7\\n"}) as d:
        ...     print(pinned_etl(d / "requirements.txt"))
        None
        >>> print(pinned_etl(None))
        None
    """
    if requirements is None or not Path(requirements).is_file():
        return None
    for line in Path(requirements).read_text().splitlines():
        if m := PIN_RE.match(line):
            return m.group(1), m.group(2)
    return None


def built_etl_version(dataset_dir: Path | str) -> str | None:
    """The ETL version in ``dataset_dir/metadata/dataset.json`` (after the last ``:`` of ``dataset_version``).

    Examples:
        >>> with yaml_disk({"metadata": {"dataset.json": {"dataset_version": "1.0.0:0.4.0"}}}) as d:
        ...     built_etl_version(d)
        '0.4.0'
        >>> with yaml_disk({"metadata": {"dataset.json": {"dataset_version": "2024-02-01"}}}) as d:
        ...     print(built_etl_version(d))
        None
        >>> with yaml_disk({"data": {}}) as d:
        ...     print(built_etl_version(d))
        None
    """
    fp = Path(dataset_dir) / "metadata" / "dataset.json"
    try:
        version = json.loads(fp.read_text()).get("dataset_version")
    except (OSError, json.JSONDecodeError, AttributeError):
        return None
    if not isinstance(version, str) or ":" not in version:
        return None
    return version.rsplit(":", 1)[1].strip() or None


def _same(a: str, b: str) -> bool:
    """Whether two version strings name the same release (``0.4`` is ``0.4.0``; a leading ``v`` is ignored).

    Examples:
        >>> _same("0.4.0", "v0.4"), _same("0.4.0", "0.4.1"), _same("2026-01", "2026-01")
        (True, False, True)
    """

    def norm(v: str) -> tuple:
        v = v.strip().removeprefix("v")
        parts = v.split(".")
        if all(p.isdigit() for p in parts):
            nums = [int(p) for p in parts]
            while len(nums) > 1 and nums[-1] == 0:
                nums.pop()
            return tuple(nums)
        return (v,)

    return norm(a) == norm(b)


def check_dataset_version(
    dataset: str, dataset_dir: Path | str, requirements: Path | None, allow_mismatch: bool = False
) -> None:
    """Fail if ``dataset_dir`` was not built by the ETL version pinned in ``requirements``.

    Nothing is checked when the dataset pins no exact ETL version. With ``allow_mismatch``, a mismatch (or an
    unreadable version) is logged as a warning instead of raising.

    Raises:
        DatasetVersionError: If the versions differ, or the built version cannot be read, and the mismatch is
            not allowed.

    Examples:
        >>> tree = {"requirements.txt": "CDSL-MEDS==0.2.0\\n",
        ...         "built": {"metadata": {"dataset.json": {"dataset_version": "1.0.0:0.4.0"}}}}
        >>> with yaml_disk(tree) as d:
        ...     check_dataset_version("CDSL", d / "built", d / "requirements.txt")
        Traceback (most recent call last):
            ...
        MEDS_DEV.datasets.version.DatasetVersionError: CDSL at .../built was built by ETL version 0.4.0, but
        MEDS-DEV's CDSL predicates are written for CDSL-MEDS==0.2.0. ...
        >>> with capture_log_to_stdout(__name__, logging.WARNING):
        ...   with yaml_disk(tree) as d:
        ...     check_dataset_version("CDSL", d / "built", d / "requirements.txt", allow_mismatch=True)
        WARNING: CDSL at .../built was built by ETL version 0.4.0, but MEDS-DEV's CDSL predicates are written
        for CDSL-MEDS==0.2.0. ... Continuing because the mismatch is allowed.

        A matching build passes, and so does a dataset with no exact pin:

        >>> tree["requirements.txt"] = "CDSL-MEDS==0.4.0\\n"
        >>> with yaml_disk(tree) as d:
        ...     check_dataset_version("CDSL", d / "built", d / "requirements.txt")
        >>> with yaml_disk({"built": {"data": {}}}) as d:
        ...     check_dataset_version("EHRShot", d / "built", None)

        A pinned dataset whose build records no ETL version cannot be checked, which also fails:

        >>> with yaml_disk({"requirements.txt": "CDSL-MEDS==0.4.0\\n", "built": {"data": {}}}) as d:
        ...     check_dataset_version("CDSL", d / "built", d / "requirements.txt")
        Traceback (most recent call last):
            ...
        MEDS_DEV.datasets.version.DatasetVersionError: Cannot tell which ETL version built CDSL at .../built:
        ...
    """
    pin = pinned_etl(requirements)
    if pin is None:
        logger.info(f"{dataset} pins no exact ETL version; not checking the version of {dataset_dir}.")
        return
    package, pinned = pin
    built = built_etl_version(dataset_dir)
    if built is None:
        msg = (
            f"Cannot tell which ETL version built {dataset} at {dataset_dir}: its metadata/dataset.json "
            f"has no 'dataset_version' of the form '<source release>:<ETL version>'. MEDS-DEV's {dataset} "
            f"predicates are written for {package}=={pinned}."
        )
    elif _same(built, pinned):
        logger.info(f"{dataset} at {dataset_dir} was built by {package}=={pinned}, as pinned.")
        return
    else:
        msg = (
            f"{dataset} at {dataset_dir} was built by ETL version {built}, but MEDS-DEV's {dataset} "
            f"predicates are written for {package}=={pinned}. ETL releases rename codes and move events, so "
            f"the task's cohort, labels or inputs may differ and results would not be comparable. Rebuild "
            f"the dataset with `meds-dev-dataset dataset={dataset}`, or update the pin and predicates in "
            f"MEDS-DEV."
        )
    if allow_mismatch:
        logger.warning(f"{msg} Continuing because the mismatch is allowed.")
        return
    raise DatasetVersionError(f"{msg} To run anyway, pass {OVERRIDE}.")
