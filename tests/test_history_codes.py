"""The ICD codes for a disease in the past, in the exclusion of the 'new diagnosis' tasks.

These tasks exclude patients with an earlier record of the disease, through a `<disease>_history` predicate
that defaults to the disease's own codes. ICD has separate codes for a disease in the past (Z85.3, personal
history of breast cancer), so a dataset with ICD codes has to name them, or known patients count as new cases:
at MIMIC-IV that was half of the breast cancer positives.
"""

import pytest
import yaml

from MEDS_DEV import DATASETS, TASKS

SUFFIX = "_history_code"
PREDICATES = {
    ds: yaml.safe_load(d["predicates"].read_text()).get("predicates") or {}
    for ds, d in DATASETS.items()
    if d["predicates"] is not None
}
NAMED = {ds: sorted(n.removesuffix(SUFFIX) for n in p if n.endswith(SUFFIX)) for ds, p in PREDICATES.items()}
FILLED = sorted(ds for ds, diseases in NAMED.items() if diseases)
# not filled yet: their cohorts could not be extracted again when the codes were added
PENDING = {"INSPECT", "INSPECT-OMOP", "MIMIC-III-CareVue"}
# a disease whose history has a code in one ICD edition only, so that some datasets cannot name it
ONE_EDITION = {"hip_fracture", "intracranial_hemorrhage", "osteoporosis"}


@pytest.mark.parametrize("dataset", FILLED)
def test_history_codes_extend_the_exclusion_and_never_the_label(dataset):
    predicates = PREDICATES[dataset]
    for disease in NAMED[dataset]:
        used = predicates[f"{disease}_history"]["expr"].removeprefix("or(").removesuffix(")").split(", ")
        assert disease in used and f"{disease}{SUFFIX}" in used
        assert "code" in predicates[disease], f"{disease} is the label and must hold its own codes only"


@pytest.mark.parametrize("dataset", FILLED)
def test_every_disease_with_a_history_code_is_filled(dataset):
    """A disease that has a history code at one dataset has one at each dataset that defines the disease."""
    known = {disease for diseases in NAMED.values() for disease in diseases} - ONE_EDITION
    assert not {d for d in known if d in PREDICATES[dataset]} - set(NAMED[dataset])


def test_the_tasks_read_the_history_predicates():
    read = {p for t in TASKS.values() for p in yaml.safe_load(t["criteria_fp"].read_text())["predicates"]}
    assert not {f"{d}_history" for diseases in NAMED.values() for d in diseases} - read


def test_pending_datasets_are_still_pending():
    assert not PENDING & set(FILLED), "filled now: remove the dataset from PENDING"
