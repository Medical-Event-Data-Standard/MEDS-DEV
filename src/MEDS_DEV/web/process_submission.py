"""Process a GitHub issue benchmark-result submission.

Drives the ``upload_benchmark_result.yaml`` workflow's per-submission step: read the issue body,
extract the fenced ``\\`\\`\\`json`` block, validate it against :class:`MEDS_DEV.results.Result`, and
write the canonical (NaN-sanitized) JSON to disk for the workflow to commit to the ``_results``
branch.

The block holds either one result (a JSON object) or a batch of results (a JSON list of objects, at most
``MAX_BATCH_SIZE``), so a grid of experiments can be submitted in a few issues instead of one issue per
result. With ``--output_dir DIR``, one result is written to ``DIR/result.json`` and a batch to
``DIR/<k>/result.json`` (``k`` = 0, 1, ... in list order). A batch is validated as a whole: if any entry is
invalid, or two entries share a (dataset, task, model), nothing is written.

The CLI (``meds-dev-process-submission``) accepts the issue body via, in priority order:

1. ``--issue_body <text>`` — the body as a direct string argument. Use this from CI (the workflow
    expands ``$ISSUE_BODY`` into the argument under safe quoting).
2. ``--issue_body_fp <path>`` — read from a file.
3. Stdin — for ad-hoc local invocation, e.g., ``cat body.txt | meds-dev-process-submission ...``.
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from ..results import Result

JSON_BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)

# A GitHub issue body holds at most 65,536 characters. That fits about 100 version 1 results, but only 10 to
# 20 version 2 results with bootstrap draws (3 to 6 KB each as compact JSON). The count cap keeps a batch
# reviewable; the body limit is checked separately so a cut-off batch gets a clear error.
MAX_BATCH_SIZE = 100
MAX_ISSUE_BODY_CHARS = 65_536
TRUNCATION_MARGIN_CHARS = 1_000

TRUNCATED_BODY_MESSAGE = (
    "The issue body is at GitHub's {limit:,}-character limit, so the JSON was probably cut off. Paste "
    "compact JSON (as written by meds-dev-pack-result, not re-indented) and split the batch over several "
    "issues."
)


def extract_result_dict_from_issue_body(body: str) -> dict[str, Any] | list[Any]:
    '''Extract the first fenced ```json ... ``` block from a GitHub issue body.

    The block is one result (an object) or a batch of results (a list of objects); see
    :func:`validate_submission`.

    The benchmark-result submission template asks contributors to paste a JSON blob inside a fenced
    code block. This helper returns the parsed JSON (a dict, or a list for a batch) without validating
    it; :func:`validate_submission` checks it entry by entry with :meth:`MEDS_DEV.results.Result.from_dict`.

    Raises:
        ValueError: If no fenced ```json``` block is found, or if the block isn't valid JSON. When the body is
            at GitHub's size limit, the error says the JSON was probably cut off.

    Examples:
        Happy path — the helper plucks out the dict regardless of surrounding prose:

        >>> body = """Hi, here's my result:
        ...
        ... ```json
        ... {"dataset": "MIMIC-IV", "result": {"acc": 0.5}}
        ... ```
        ...
        ... Thanks!"""
        >>> extract_result_dict_from_issue_body(body)
        {'dataset': 'MIMIC-IV', 'result': {'acc': 0.5}}

        Multi-line JSON inside the block works:

        >>> body = """
        ... ```json
        ... {
        ...   "dataset": "MIMIC-IV",
        ...   "result": {"acc": 0.5}
        ... }
        ... ```
        ... """
        >>> extract_result_dict_from_issue_body(body)
        {'dataset': 'MIMIC-IV', 'result': {'acc': 0.5}}

        Missing block:

        >>> extract_result_dict_from_issue_body("no fenced block here")
        Traceback (most recent call last):
            ...
        ValueError: No ```json``` fenced block found in issue body.

        Malformed JSON inside the block:

        >>> extract_result_dict_from_issue_body("""
        ... ```json
        ... {not valid json
        ... ```
        ... """)
        Traceback (most recent call last):
            ...
        ValueError: Issue body's ```json``` block is not valid JSON: ...

        A body at GitHub's size limit whose block does not parse was most likely cut off:

        >>> cut = "```json" + chr(10) + "[" + '{"a": 1}, ' * 7000
        >>> extract_result_dict_from_issue_body(cut)
        Traceback (most recent call last):
            ...
        ValueError: The issue body is at GitHub's 65,536-character limit, so the JSON was probably ...
    '''
    near_limit = len(body) >= MAX_ISSUE_BODY_CHARS - TRUNCATION_MARGIN_CHARS
    match = JSON_BLOCK_RE.search(body)
    if match is None:
        if near_limit and "```json" in body:
            raise ValueError(TRUNCATED_BODY_MESSAGE.format(limit=MAX_ISSUE_BODY_CHARS))
        raise ValueError("No ```json``` fenced block found in issue body.")
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError as e:
        if near_limit:
            raise ValueError(TRUNCATED_BODY_MESSAGE.format(limit=MAX_ISSUE_BODY_CHARS)) from e
        raise ValueError(f"Issue body's ```json``` block is not valid JSON: {e}") from e


def validate_submission(submission: Any) -> list[Result]:
    """Validate one result (a dict) or a batch of results (a list of dicts), all or nothing.

    Examples:
        >>> one = {"dataset": "MIMIC-IV", "task": "t", "model": "m", "result": {"acc": 0.5},
        ...        "timestamp": "2026-01-01T00:00:00+00:00", "version": "foo"}
        >>> [r.model for r in validate_submission(one)]
        ['m']
        >>> [r.model for r in validate_submission([one, dict(one, model="m2")])]
        ['m', 'm2']
        >>> validate_submission([])
        Traceback (most recent call last):
            ...
        ValueError: A batch submission must list at least one result.
        >>> validate_submission([one] * (MAX_BATCH_SIZE + 1))
        Traceback (most recent call last):
            ...
        ValueError: A batch submission holds at most 100 results (got 101); split it over several issues.
        >>> validate_submission([one, one])
        Traceback (most recent call last):
            ...
        ValueError: Batch entries 0 and 1 are both a result for (MIMIC-IV, t, m).
        >>> validate_submission([one, "not a result"])
        Traceback (most recent call last):
            ...
        ValueError: Batch entry 1 is not a JSON object.
        >>> validate_submission([one, {"dataset": "MIMIC-IV"}])
        Traceback (most recent call last):
            ...
        ValueError: Batch entry 1 is not a valid result: ...
        >>> validate_submission(3)
        Traceback (most recent call last):
            ...
        ValueError: The ```json``` block must hold a result object or a list of result objects.

        Each result must be under its size cap (1.5 KB for version 1, 16 KB for version 2), as checked by
        ``meds-dev-validate-result``:

        >>> validate_submission(dict(one, result={"acc": list(range(1000))}))
        Traceback (most recent call last):
            ...
        ValueError: Result is too large (... KB > 1.5 KB)
        >>> validate_submission([one, dict(one, model="m2", result={"acc": list(range(1000))})])
        Traceback (most recent call last):
            ...
        ValueError: Batch entry 1 is not a valid result: Result is too large (... KB > 1.5 KB)
    """
    if isinstance(submission, dict):
        result = Result.from_dict(submission)  # validates via __post_init__
        result.check_size()
        return [result]
    if not isinstance(submission, list):
        raise ValueError("The ```json``` block must hold a result object or a list of result objects.")
    if not submission:
        raise ValueError("A batch submission must list at least one result.")
    if len(submission) > MAX_BATCH_SIZE:
        raise ValueError(
            f"A batch submission holds at most {MAX_BATCH_SIZE} results (got {len(submission)}); "
            "split it over several issues."
        )
    results, seen = [], {}
    for i, entry in enumerate(submission):
        if not isinstance(entry, dict):
            raise ValueError(f"Batch entry {i} is not a JSON object.")
        try:
            result = Result.from_dict(entry)
            result.check_size()
        except Exception as e:
            raise ValueError(f"Batch entry {i} is not a valid result: {e}") from e
        key = (result.dataset, result.task, result.model)
        if key in seen:
            raise ValueError(f"Batch entries {seen[key]} and {i} are both a result for ({', '.join(key)}).")
        seen[key] = i
        results.append(result)
    return results


def _clear_output_dir(output_dir: Path, do_overwrite: bool) -> None:
    """Remove an earlier run's results from one issue's folder, and refuse any other folder.

    An issue's folder holds either ``result.json`` (one result) or the entry folders ``0/``, ``1/``, ...,
    ``<n-1>/``, each holding only ``result.json`` (a batch). Anything else, such as the ``_results`` folder
    itself (its issue folders are numbered from 1, never 0), is not cleared: nothing is removed and an error
    is raised, so a wrong ``--output_dir`` cannot delete other issues' results.

    Examples:
        >>> import tempfile
        >>> with tempfile.TemporaryDirectory() as d:
        ...     d = Path(d)
        ...     _ = (d / "result.json").write_text("{}")
        ...     for k in ("0", "1"):
        ...         (d / k).mkdir()
        ...         _ = (d / k / "result.json").write_text("{}")
        ...     try:
        ...         _clear_output_dir(d, do_overwrite=False)
        ...     except FileExistsError:
        ...         print("not cleared without do_overwrite")
        ...     _clear_output_dir(d, do_overwrite=True)
        ...     print(sorted(p.name for p in d.iterdir()))
        not cleared without do_overwrite
        []
        >>> with tempfile.TemporaryDirectory() as d:
        ...     d = Path(d)
        ...     for issue in ("41", "42"):
        ...         (d / issue).mkdir()
        ...         _ = (d / issue / "result.json").write_text("{}")
        ...     _clear_output_dir(d, do_overwrite=True)
        Traceback (most recent call last):
            ...
        ValueError: ... does not look like one issue's result folder (it holds 41, 42); not clearing it.
        >>> with tempfile.TemporaryDirectory() as d:
        ...     _clear_output_dir(Path(d) / "new", do_overwrite=False)  # missing or empty: nothing to do
    """
    if not output_dir.exists() or not any(output_dir.iterdir()):
        return
    if not do_overwrite:
        raise FileExistsError(f"{output_dir} is not empty; pass do_overwrite to replace it.")
    children = list(output_dir.iterdir())
    entries = sorted((p for p in children if p.is_dir() and p.name.isdigit()), key=lambda p: int(p.name))
    single = output_dir / "result.json"
    is_issue_folder = (
        all(p == single or p in entries for p in children)
        and (not single.exists() or single.is_file())
        and [p.name for p in entries] == [str(k) for k in range(len(entries))]
        and all([c.name for c in p.iterdir()] == ["result.json"] for p in entries)
    )
    if not is_issue_folder:
        names = ", ".join(sorted(p.name for p in children)[:5])
        raise ValueError(
            f"{output_dir} does not look like one issue's result folder (it holds {names}); not clearing it."
        )
    single.unlink(missing_ok=True)
    for p in entries:
        shutil.rmtree(p)


def process_submission(
    body: str,
    result_fp: Path | None = None,
    do_overwrite: bool = False,
    output_dir: Path | None = None,
) -> int:
    """Extract one result or a batch from an issue body, validate it, and write the canonical JSON to disk.

    With ``output_dir``, one result goes to ``output_dir/result.json`` and a batch to
    ``output_dir/<k>/result.json``; ``do_overwrite`` first clears ``output_dir`` (a re-labelled issue whose
    body changed between one result and a batch leaves nothing stale; see :func:`_clear_output_dir`).
    ``result_fp`` (one result only) is
    kept for single-result callers. Returns the number of results written.
    """
    submission = extract_result_dict_from_issue_body(body)
    results = validate_submission(submission)
    batch = isinstance(submission, list)
    if output_dir is None:
        if result_fp is None:
            raise ValueError("Give result_fp or output_dir.")
        if batch:
            raise ValueError("A batch submission needs output_dir (one result.json per entry).")
        results[0].to_json(result_fp, do_overwrite=do_overwrite)
        return 1
    _clear_output_dir(output_dir, do_overwrite)
    if not batch:
        results[0].to_json(output_dir / "result.json")
        return 1
    for k, result in enumerate(results):
        result.to_json(output_dir / str(k) / "result.json")
    return len(results)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Extract a ```json``` block from a GitHub issue body, validate it as a MEDS-DEV "
            "result, and write the validated JSON to a file."
        ),
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--issue_body",
        default=None,
        help="The issue body text, passed directly. Takes priority over --issue_body_fp / stdin.",
    )
    source.add_argument(
        "--issue_body_fp",
        type=Path,
        default=None,
        help="Path to a file containing the issue body text.",
    )
    out = parser.add_mutually_exclusive_group(required=True)
    out.add_argument(
        "--result_fp",
        type=Path,
        help="Path to write the validated result JSON to (one result only).",
    )
    out.add_argument(
        "--output_dir",
        type=Path,
        help="Directory to write DIR/result.json (one result) or DIR/<k>/result.json (a batch) to.",
    )
    parser.add_argument(
        "--do_overwrite",
        action="store_true",
        help="Overwrite the output file if it already exists.",
    )
    args = parser.parse_args()

    if args.issue_body is not None:
        body = args.issue_body
    elif args.issue_body_fp is not None:
        body = args.issue_body_fp.read_text()
    elif not sys.stdin.isatty():
        body = sys.stdin.read()
    else:
        parser.error("No issue body provided. Pass --issue_body, --issue_body_fp, or pipe on stdin.")

    n = process_submission(body, args.result_fp, do_overwrite=args.do_overwrite, output_dir=args.output_dir)
    print(f"Wrote {n} validated result(s).")
