"""The ICD codes for a disease in the past, in the exclusion of the 'new diagnosis' tasks.

These tasks exclude patients with an earlier record of the disease, through a `<disease>_history` predicate
that defaults to the disease's own codes. ICD has separate codes for a disease in the past (Z85.3, personal
history of breast cancer), so a dataset with ICD codes has to name them, or known patients count as new cases:
at MIMIC-IV that was half of the breast cancer positives. Other codes show the same disease under a wider
code, or name a form, a stage or the treatment of it (Z99.2, dialysis, before end-stage renal disease).
"""

import re

import pytest
import yaml

from MEDS_DEV import DATASETS, TASKS

SUFFIX = "_history_code"


def _load(path) -> dict:
    return yaml.load(path.read_text(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


PREDICATES = {
    ds: _load(d["predicates"]).get("predicates") or {}
    for ds, d in DATASETS.items()
    if d["predicates"] is not None
}
NAMED = {ds: sorted(n.removesuffix(SUFFIX) for n in p if n.endswith(SUFFIX)) for ds, p in PREDICATES.items()}
FILLED = sorted(ds for ds, diseases in NAMED.items() if diseases)
CONFIGS = [_load(files["criteria_fp"]) for files in TASKS.values()]
# its ICD codes are cut to 3 characters: Z85 is any cancer, and I25 holds the disease itself
CATEGORIES_ONLY = {"INSPIRE"}


def _editions(dataset: str, name: str) -> set[str]:
    """The ICD editions a predicate names codes of, as datasets spell them.

    These are `DIAGNOSIS//ICD//10CM//I21`, `ICD10CM//I21` and `ICD10CM/I21`, and the same with 9CM.
    """
    predicate = PREDICATES[dataset].get(name) or {}
    if "expr" in predicate:
        parts = set(re.findall(r"\w+", predicate["expr"])) - {"or", "and", name}
        return {e for part in parts for e in _editions(dataset, part)}
    return set(re.findall(r"(?<!\d)(10|9)CM/", str(predicate.get("code", ""))))


# the same disease under another code, by ICD edition
SAME_DISEASE = {
    "alzheimer_disease": {"10": ["F03"], "9": ["290.0", "294.2"]},
    "aortic_stenosis": {"9": ["424.1"]},
    "asthma": {"9": ["493.2"]},
    "chronic_respiratory_failure": {"10": ["J96.2", "Z99.81"], "9": ["518.84", "V46.2"]},
    "end_stage_renal_disease": {"10": ["Z94.0", "Z99.2"], "9": ["V42.0", "V45.1"]},
    "essential_hypertension": {"10": ["I11", "I12", "I13"], "9": ["402", "403", "404"]},
    "hypothyroidism": {"10": ["E89.0"], "9": ["244.0", "244.1"]},
    "peripheral_artery_disease": {
        "10": ["E10.51", "E10.52", "E11.51", "E11.52", "E13.51", "E13.52", "I70.9"],
        "9": ["250.7", "440.9"],
    },
    "pyelonephritis": {"10": ["N12"], "9": ["590.8"]},
}


# the editions that have a code for the disease in the past
HAS_CODE = {}
for _ds in sorted(set(FILLED) - CATEGORIES_ONLY):
    for _disease in NAMED[_ds]:
        HAS_CODE.setdefault(_disease, set()).update(_editions(_ds, _disease + SUFFIX))


@pytest.mark.parametrize("dataset", FILLED)
def test_history_codes_extend_the_exclusion(dataset):
    for disease in NAMED[dataset]:
        used = re.findall(r"\w+", PREDICATES[dataset][f"{disease}_history"]["expr"])[1:]
        # a label that is one event under conditions keeps the event itself in `<disease>_event`
        assert {disease, f"{disease}_event"} & set(used), f"{disease}: the history must hold its own codes"
        assert f"{disease}{SUFFIX}" in used


@pytest.mark.parametrize("dataset", sorted(set(PREDICATES) - CATEGORIES_ONLY))
def test_a_dataset_names_every_history_code_it_can(dataset):
    """In the ICD editions that the dataset names the disease in.

    That holds for all diseases of a dataset with history codes, and at every dataset for the tasks it is
    listed for. Hip fracture has a history code in ICD-9-CM only (V54.13), so NWICU cannot name one.
    """
    listed = [c for c in CONFIGS if dataset in (c["metadata"].get("supported_datasets") or [])]
    read = {p.removesuffix("_history") for c in listed for p in c["predicates"] if p.endswith("_history")}
    diseases = set(HAS_CODE) if dataset in FILLED else set(HAS_CODE) & read
    missing = {}
    for disease in diseases:
        own = _editions(dataset, disease) | _editions(dataset, f"{disease}_event")
        if lacks := (own & HAS_CODE[disease]) - _editions(dataset, disease + SUFFIX):
            missing[disease] = sorted(lacks)
    assert not missing


@pytest.mark.parametrize("dataset", sorted(set(FILLED) - CATEGORIES_ONLY))
def test_other_codes_of_the_same_disease_exclude_and_are_no_label(dataset):
    wrong = []
    for disease in sorted(set(SAME_DISEASE) & set(PREDICATES[dataset])):
        own = str(PREDICATES[dataset][disease].get("code"))
        for prefix, edition in set(re.findall(r"((?:\w+/+)*\w*?(10|9)CM/+)", own)):
            for code in SAME_DISEASE[disease].get(edition, []):
                spelled = [prefix + code, prefix + code.replace(".", "")]
                extra = PREDICATES[dataset][disease + SUFFIX]["code"]["regex"]
                if not any(re.search(extra, s) for s in spelled):
                    wrong.append(f"{disease}: {code} does not exclude")
                if any(re.search(PREDICATES[dataset][disease]["code"]["regex"], s) for s in spelled):
                    wrong.append(f"{disease}: {code} is a label")
    assert not wrong


def test_the_tasks_read_the_history_predicates():
    read = {p for config in CONFIGS for p in config["predicates"]}
    assert not {f"{d}_history" for diseases in NAMED.values() for d in diseases} - read
