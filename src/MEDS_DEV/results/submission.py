"""Why a result was submitted: an optional ``submission`` block on a result.

A result may carry ``{"submission": {"reason": ..., "notes": ...}}``, both keys optional:

- ``reason``: one of :data:`REASONS`: ``new`` (a first result for this model, dataset and task),
  ``reproduction`` (a rerun of an existing result, to check it), ``hardware`` (a rerun on different hardware
  or software) or ``correction`` (it replaces an earlier result that was wrong);
- ``notes``: free text for the readers of the leaderboard, such as the hardware it ran on or what changed, at
  most :data:`MAX_NOTES_CHARS` characters. It is public: no paths, host names, patient data or secrets.

``meds-dev-submit --reason ... --notes ...`` writes it; results without it are read as before.
"""

from collections.abc import Mapping
from typing import Any

REASONS = ("new", "reproduction", "hardware", "correction")
# A packed result must stay under `MAX_SIZE_KB` (see `results/__main__.py`); notes are kept short for that.
MAX_NOTES_CHARS = 280


def validate_submission_block(block: Any) -> None:
    """Checks a result's ``submission`` block. Returns nothing; raises ``ValueError`` if it is malformed.

    Examples:
        >>> validate_submission_block({"reason": "hardware", "notes": "Rerun on 1x H100 with bf16."})
        >>> validate_submission_block({})
        >>> validate_submission_block({"reason": "rerun"})
        Traceback (most recent call last):
            ...
        ValueError: submission.reason must be one of ('new', ...), got 'rerun'.
        >>> validate_submission_block({"notes": 3})
        Traceback (most recent call last):
            ...
        ValueError: submission.notes must be a string.
        >>> validate_submission_block({"notes": "x" * 281})
        Traceback (most recent call last):
            ...
        ValueError: submission.notes holds 281 characters; at most 280.
        >>> validate_submission_block({"reason": "new", "author": "me"})
        Traceback (most recent call last):
            ...
        ValueError: submission has unexpected keys ['author']; allowed: notes, reason.
        >>> validate_submission_block("new")
        Traceback (most recent call last):
            ...
        ValueError: submission must be a mapping.
    """
    if not isinstance(block, Mapping):
        raise ValueError("submission must be a mapping.")
    if unknown := sorted(set(block) - {"reason", "notes"}):
        raise ValueError(f"submission has unexpected keys {unknown}; allowed: notes, reason.")
    reason = block.get("reason")
    if reason is not None and reason not in REASONS:
        raise ValueError(f"submission.reason must be one of {REASONS}, got {reason!r}.")
    notes = block.get("notes")
    if notes is not None:
        if not isinstance(notes, str):
            raise ValueError("submission.notes must be a string.")
        if len(notes) > MAX_NOTES_CHARS:
            raise ValueError(f"submission.notes holds {len(notes)} characters; at most {MAX_NOTES_CHARS}.")
