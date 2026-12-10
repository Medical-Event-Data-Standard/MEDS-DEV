"""How a model's run on a task ended, when it did not simply succeed.

A result may carry an optional ``status`` block of booleans, so the website can tell apart a model that was
not run, one that broke, and one whose training did not converge:

- ``unsupported``: the model does not support this task (or dataset); it was not run, so the result has no
  metrics. Not a bug.
- ``failed``: the run broke (a bug, a crash, or running out of time or memory); the result has no metrics.
- ``converged``: whether training converged. ``false`` with metrics is a result to read with care (e.g. an
  optimizer stopped at its iteration limit); left out when unknown or when the model was not trained.

A result without the block is an ordinary, successful one.
"""

from collections.abc import Mapping
from typing import Any

STATUS_KEYS = ("unsupported", "failed", "converged")


def validate_status(status: Any, result: Mapping[str, Any]) -> None:
    """Checks a result's ``status`` block against its metrics. Raises ``ValueError`` if it is malformed.

    Examples:
        >>> validate_status({"converged": False}, {"samples_equally_weighted": {"roc_auc_score": 0.7}})
        >>> validate_status({"failed": True}, {})
        >>> validate_status({"unsupported": True, "failed": False}, {})
        >>> validate_status({"failed": True}, {"samples_equally_weighted": {"roc_auc_score": 0.7}})
        Traceback (most recent call last):
            ...
        ValueError: A failed result cannot have metrics.
        >>> validate_status({"unsupported": True, "failed": True}, {})
        Traceback (most recent call last):
            ...
        ValueError: A result cannot be both unsupported and failed.
        >>> validate_status({"unsupported": True, "converged": False}, {})
        Traceback (most recent call last):
            ...
        ValueError: converged only applies to a model that ran to the end (not unsupported or failed).
        >>> validate_status({"failed": "yes"}, {})
        Traceback (most recent call last):
            ...
        ValueError: status.failed must be true or false.
        >>> validate_status({"error": "Traceback ..."}, {})
        Traceback (most recent call last):
            ...
        ValueError: status has unexpected keys ['error']; allowed: unsupported, failed, converged.
    """
    if not isinstance(status, Mapping):
        raise ValueError("status must be a mapping.")
    if unknown := sorted(set(status) - set(STATUS_KEYS)):
        raise ValueError(f"status has unexpected keys {unknown}; allowed: {', '.join(STATUS_KEYS)}.")
    for key, v in status.items():
        if not isinstance(v, bool):
            raise ValueError(f"status.{key} must be true or false.")
    unsupported, failed = status.get("unsupported", False), status.get("failed", False)
    if unsupported and failed:
        raise ValueError("A result cannot be both unsupported and failed.")
    if (unsupported or failed) and "converged" in status:
        raise ValueError("converged only applies to a model that ran to the end (not unsupported or failed).")
    if (unsupported or failed) and result:
        raise ValueError(f"A{'n unsupported' if unsupported else ' failed'} result cannot have metrics.")
