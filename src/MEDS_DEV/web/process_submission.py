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

# A GitHub issue body holds at most 65,536 characters (roughly 80 results); the cap keeps a batch reviewable.
MAX_BATCH_SIZE = 100


def extract_result_dict_from_issue_body(body: str) -> dict[str, Any] | list[Any]:
    '''Extract the first fenced ```json ... ``` block from a GitHub issue body.

    The block is one result (an object) or a batch of results (a list of objects); see
    :func:`validate_submission`.

    The benchmark-result submission template asks contributors to paste a JSON blob inside a fenced
    code block. This helper returns the parsed dict so a caller can hand it to
    :meth:`MEDS_DEV.results.Result.from_dict` for validation.

    Raises:
        ValueError: If no fenced ```json``` block is found, or if the block isn't valid JSON.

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
    '''
    match = JSON_BLOCK_RE.search(body)
    if match is None:
        raise ValueError("No ```json``` fenced block found in issue body.")
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError as e:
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
    """
    if isinstance(submission, dict):
        return [Result.from_dict(submission)]  # validates via __post_init__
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
        except Exception as e:
            raise ValueError(f"Batch entry {i} is not a valid result: {e}") from e
        key = (result.dataset, result.task, result.model)
        if key in seen:
            raise ValueError(f"Batch entries {seen[key]} and {i} are both a result for ({', '.join(key)}).")
        seen[key] = i
        results.append(result)
    return results


def process_submission(
    body: str,
    result_fp: Path | None = None,
    do_overwrite: bool = False,
    output_dir: Path | None = None,
) -> int:
    """Extract one result or a batch from an issue body, validate it, and write the canonical JSON to disk.

    With ``output_dir``, one result goes to ``output_dir/result.json`` and a batch to
    ``output_dir/<k>/result.json``; ``do_overwrite`` first clears ``output_dir`` (a re-labelled issue whose
    body changed between one result and a batch leaves nothing stale). ``result_fp`` (one result only) is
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
    if output_dir.exists() and any(output_dir.iterdir()):
        if not do_overwrite:
            raise FileExistsError(f"{output_dir} is not empty; pass do_overwrite to replace it.")
        shutil.rmtree(output_dir)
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
