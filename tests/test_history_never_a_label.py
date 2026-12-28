"""A record that the disease was there before may exclude a patient, and never be the event that is predicted.

ICD has codes for a disease in the past (Z85.3, personal history of breast cancer). The `<disease>_history`
predicates hold them. In a label, such a code would turn a patient who had the disease years ago into a new
case; as the trigger, it would date the disease to the day on which somebody wrote down the history.
"""

import re

import pytest
import yaml

from MEDS_DEV import DATASETS, TASKS

HISTORY = re.compile(r"_(history_code|listed_history|pmh)$")


def _load(path) -> dict:
    return yaml.load(path.read_text(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


PREDICATES = {
    ds: _load(d["predicates"]).get("predicates") or {}
    for ds, d in DATASETS.items()
    if d["predicates"] is not None
}
CONFIGS = {task: _load(files["criteria_fp"]) for task, files in TASKS.items()}


def _names(value) -> set[str]:
    """The predicate names in a predicate's `expr`, `within`, `during` or in a trigger."""
    if isinstance(value, dict):
        return {n for k, v in value.items() if k not in ("code", "other_cols") for n in _names(v)}
    if isinstance(value, list):
        return {n for v in value for n in _names(v)}
    return set(re.findall(r"[A-Za-z_]\w*", value)) if isinstance(value, str) else set()


def _reached(names: set[str], predicates: dict) -> set[str]:
    todo, seen = set(names), set()
    while todo:
        name = todo.pop()
        seen.add(name)
        todo |= (_names(predicates.get(name)) & set(predicates)) - seen
    return seen


@pytest.mark.parametrize("dataset", sorted(PREDICATES))
def test_no_history_predicate_reaches_a_label_or_trigger(dataset):
    found = {}
    for task, config in CONFIGS.items():
        predicates = {**config["predicates"], **PREDICATES[dataset]}
        labels = {w["label"] for w in config["windows"].values() if w.get("label")}
        reached = _reached(labels | _names(config["trigger"]), predicates)
        if bad := sorted(n for n in reached if HISTORY.search(n)):
            found[task] = bad
    assert not found
