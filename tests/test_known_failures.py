"""Fast checks of ``tests/known_failures.yaml``: every listed combination must exist and be tested.

An entry that names a renamed or removed model, dataset or task would silently stop matching any test, so the
list would no longer say what it claims to.
"""

import pytest

from MEDS_DEV import DATASETS, MODELS, TASKS
from tests.utils import load_known_failures

KNOWN = load_known_failures()


def test_known_failures_is_not_empty_or_malformed():
    assert KNOWN, "known_failures.yaml lists nothing; delete it, or the loader is broken"


@pytest.mark.parametrize(("model", "dataset", "task"), sorted(KNOWN), ids="-".join)
def test_known_failure_names_a_tested_combination(model, dataset, task):
    entry = KNOWN[model, dataset, task]
    assert model in MODELS, f"unknown model {model!r}"
    assert dataset in DATASETS, f"unknown dataset {dataset!r}"
    assert task in TASKS, f"unknown task {task!r}"
    assert dataset in TASKS[task]["metadata"].supported_datasets, f"{task} does not support {dataset}"
    assert isinstance(entry["issue"], int) and entry["issue"] > 0, "issue must be an issue number"
    assert isinstance(entry["run"], bool), "run must be true or false"
    assert entry["reason"].strip(), "reason must not be empty"
