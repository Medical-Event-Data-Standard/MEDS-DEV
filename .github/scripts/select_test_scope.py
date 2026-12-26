#!/usr/bin/env python3
"""Determine which CI test lanes to run based on changed files.

Usage:
    python select_test_scope.py <base_ref> <head_ref>

Outputs GitHub Actions outputs via $GITHUB_OUTPUT (or prints to stdout if not set).

A changed task YAML normally runs the task lane (the task on every demo dataset that supports it). If the
only change is to ``metadata.supported_datasets`` (as when a PR registers a new dataset in many tasks), the
task's existing pairs are unchanged, so it runs the dataset lane for each *added* dataset instead (that lane
covers every task listing the dataset); removed datasets need no test.
"""

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable

import yaml


def get_changed_files(base_ref: str, head_ref: str) -> list[str]:
    """Return list of files changed between base_ref and head_ref."""
    result = subprocess.run(
        ["git", "diff", "--name-only", f"{base_ref}...{head_ref}"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [f for f in result.stdout.strip().split("\n") if f]


def read_at_ref(ref: str, path: str) -> str | None:
    """Return the contents of ``path`` at git ``ref``, or None if it does not exist there."""
    result = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


def added_supported_datasets(base_text: str | None, head_text: str | None) -> set[str] | None:
    """Return the datasets added to a task's ``supported_datasets`` if nothing else changed, else None.

    Args:
        base_text: The task YAML before the change, or None if the file is new.
        head_text: The task YAML after the change, or None if the file was deleted.

    Returns:
        The datasets added to ``metadata.supported_datasets`` (possibly empty) when the parsed configs are
        otherwise identical, or None when anything else changed (or the file is new, deleted or invalid YAML).

    Examples:
        >>> base = "{metadata: {supported_datasets: [A, B]}, trigger: x}"
        >>> sorted(added_supported_datasets(base, "{metadata: {supported_datasets: [A, B, C]}, trigger: x}"))
        ['C']
        >>> added_supported_datasets(base, "{metadata: {supported_datasets: [A]}, trigger: x}")
        set()
        >>> print(added_supported_datasets(base, "{metadata: {supported_datasets: [A, C]}, trigger: y}"))
        None
        >>> print(added_supported_datasets(None, base))
        None
        >>> print(added_supported_datasets(base, "trigger: [unclosed"))
        None
    """
    if base_text is None or head_text is None:
        return None

    def split(text: str) -> tuple[dict, set[str]] | None:
        try:
            cfg = yaml.safe_load(text)
        except yaml.YAMLError:
            return None
        metadata = cfg.get("metadata") if isinstance(cfg, dict) else None
        if not isinstance(metadata, dict):
            return None
        datasets = metadata.get("supported_datasets") or []
        if not isinstance(datasets, list):
            return None
        rest = {**cfg, "metadata": {k: v for k, v in metadata.items() if k != "supported_datasets"}}
        return rest, set(datasets)

    base, head = split(base_text), split(head_text)
    if base is None or head is None or base[0] != head[0]:
        return None
    return head[1] - base[1]


# Patterns for files that are docs/metadata only and never affect test outcomes.
DOCS_ONLY_PATTERNS = [
    r"^README\.md$",
    r"^docs/",
    r"^templates/",
    r"^\.github/ISSUE_TEMPLATE/",
    r"^refs\.bib$",
    r"^LICENSE$",
    r"^\.gitignore$",
    r"^CONTRIBUTORS\.md$",
    r"^CLAUDE\.md$",
    r"^\.pre-commit-config\.yaml$",
    r"^src/MEDS_DEV/.+/README\.md$",
    r"^src/MEDS_DEV/.+/refs\.bib$",
    # Hosted cohort stats: data read by the fast checks only (tests/test_cohort_stats.py), never by a lane.
    r"^cohort_stats/",
]

# Patterns for shared/core files that should trigger a full run.
CORE_PATTERNS = [
    r"^src/MEDS_DEV/__init__\.py$",
    r"^src/MEDS_DEV/utils\.py$",
    r"^src/MEDS_DEV/configs/",
    r"^src/MEDS_DEV/evaluation/",
    r"^src/MEDS_DEV/results/",
    r"^src/MEDS_DEV/datasets/__init__\.py$",
    r"^src/MEDS_DEV/datasets/__main__\.py$",
    r"^src/MEDS_DEV/tasks/__init__\.py$",
    r"^src/MEDS_DEV/tasks/__main__\.py$",
    r"^src/MEDS_DEV/models/__init__\.py$",
    r"^src/MEDS_DEV/models/__main__\.py$",
    r"^tests/conftest\.py$",
    r"^tests/utils\.py$",
    r"^pyproject\.toml$",
    r"^uv\.lock$",
    r"^\.github/workflows/",
    r"^\.github/actions/",
    r"^\.github/scripts/",
]

# Component-scoped patterns
DATASET_PATTERN = re.compile(r"^src/MEDS_DEV/datasets/([^/]+)/")
TASK_PATTERN = re.compile(r"^src/MEDS_DEV/tasks/(.+)\.yaml$")
MODEL_PATTERN = re.compile(r"^src/MEDS_DEV/models/(.+?)/[^/]+$")

# Test file patterns that map to specific lanes
TEST_DATASET_PATTERN = re.compile(r"^tests/test_0_datasets\.py$")
TEST_TASK_PATTERN = re.compile(r"^tests/test_1_tasks\.py$")
TEST_MODEL_PATTERNS = [
    re.compile(r"^tests/test_1_unsupervised_models\.py$"),
    re.compile(r"^tests/test_2_supervised_models\.py$"),
]
TEST_EVAL_PATTERN = re.compile(r"^tests/test_3_evaluation\.py$")
TEST_PACKAGING_PATTERN = re.compile(r"^tests/test_4_result_packaging\.py$")


def classify_changes(
    changed_files: list[str],
    read_versions: Callable[[str], tuple[str | None, str | None]] | None = None,
) -> dict:
    """Classify changed files into test scope decisions.

    Args:
        changed_files: Paths changed between the base and head refs.
        read_versions: Maps a path to its (base, head) contents, None where the file does not exist. If given,
            a task YAML whose only change is to ``metadata.supported_datasets`` runs the dataset lane for the
            added datasets instead of the task lane (see the module docstring). If None, every changed task
            YAML runs the task lane.

    Returns:
        The scope decision: ``run_full``, ``docs_only``, the sorted ``changed_datasets``, ``changed_tasks``
        and ``changed_models``, and a human-readable ``reason``.
    """
    changed_datasets: set[str] = set()
    changed_tasks: set[str] = set()
    changed_models: set[str] = set()
    run_full = False
    is_docs_only = True
    reasons: list[str] = []
    datasets_only_tasks = 0

    for filepath in changed_files:
        # Check docs-only
        is_doc = any(re.match(p, filepath) for p in DOCS_ONLY_PATTERNS)

        if not is_doc:
            is_docs_only = False

        # Check core patterns → promote to full
        if any(re.match(p, filepath) for p in CORE_PATTERNS):
            run_full = True
            reasons.append(f"core file changed: {filepath}")
            continue

        if is_doc:
            continue

        # Check dataset-scoped
        m = DATASET_PATTERN.match(filepath)
        if m:
            changed_datasets.add(m.group(1))
            continue

        # Check task-scoped — resolve to logical task name (slash-separated, no .yaml)
        m = TASK_PATTERN.match(filepath)
        if m:
            added = added_supported_datasets(*read_versions(filepath)) if read_versions else None
            if added is None:
                changed_tasks.add(m.group(1))
            else:
                changed_datasets.update(added)
                datasets_only_tasks += 1
            continue

        # Check model-scoped
        m = MODEL_PATTERN.match(filepath)
        if m:
            changed_models.add(m.group(1))
            continue

        # Test file changes — map to appropriate lane or promote to full
        if TEST_DATASET_PATTERN.match(filepath):
            run_full = True
            reasons.append(f"dataset test file changed: {filepath}")
        elif TEST_TASK_PATTERN.match(filepath):
            run_full = True
            reasons.append(f"task test file changed: {filepath}")
        elif any(p.match(filepath) for p in TEST_MODEL_PATTERNS):
            run_full = True
            reasons.append(f"model test file changed: {filepath}")
        elif TEST_EVAL_PATTERN.match(filepath) or TEST_PACKAGING_PATTERN.match(filepath):
            run_full = True
            reasons.append(f"evaluation/packaging test changed: {filepath}")
        elif filepath.startswith("tests/"):
            # Any other test file change (e.g., test_registry_validation.py) → just fast checks
            reasons.append(f"non-integration test file changed: {filepath}")
        else:
            # Unknown file — conservative: promote to full
            run_full = True
            reasons.append(f"unclassified file changed: {filepath}")

    if datasets_only_tasks:
        reasons.append(f"{datasets_only_tasks} task file(s) changed only supported_datasets")

    if not changed_files:
        is_docs_only = False
        run_full = True
        reasons.append("no changed files detected — running full")

    return {
        "run_full": run_full,
        "docs_only": is_docs_only and not run_full,
        "changed_datasets": sorted(changed_datasets),
        "changed_tasks": sorted(changed_tasks),
        "changed_models": sorted(changed_models),
        "reason": "; ".join(reasons) if reasons else "component-scoped changes only",
    }


def set_output(name: str, value: str):
    """Write a GitHub Actions output variable."""
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a") as f:
            f.write(f"{name}={value}\n")
    else:
        print(f"{name}={value}")


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <base_ref> <head_ref>", file=sys.stderr)
        sys.exit(1)

    base_ref = sys.argv[1]
    head_ref = sys.argv[2]

    changed_files = get_changed_files(base_ref, head_ref)
    # Compare against the merge base, as `git diff base...head` does.
    merge_base = subprocess.run(
        ["git", "merge-base", base_ref, head_ref], capture_output=True, text=True, check=True
    ).stdout.strip()
    scope = classify_changes(
        changed_files, lambda path: (read_at_ref(merge_base, path), read_at_ref(head_ref, path))
    )

    set_output("run_full", json.dumps(scope["run_full"]))
    set_output("docs_only", json.dumps(scope["docs_only"]))
    set_output("changed_datasets", json.dumps(scope["changed_datasets"]))
    set_output("changed_tasks", json.dumps(scope["changed_tasks"]))
    set_output("changed_models", json.dumps(scope["changed_models"]))
    set_output("reason", scope["reason"])

    # Print summary to CI logs
    print(f"Changed files ({len(changed_files)}):")
    for f in changed_files:
        print(f"  {f}")
    print("\nScope decision:")
    print(f"  run_full: {scope['run_full']}")
    print(f"  docs_only: {scope['docs_only']}")
    print(f"  changed_datasets: {scope['changed_datasets']}")
    print(f"  changed_tasks: {scope['changed_tasks']}")
    print(f"  changed_models: {scope['changed_models']}")
    print(f"  reason: {scope['reason']}")


if __name__ == "__main__":
    main()
