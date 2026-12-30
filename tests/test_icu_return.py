"""ICU readmission tasks: a move between units that eICU records as a new ICU stay is no return to the ICU."""

import re

import pytest
from omegaconf import OmegaConf

from MEDS_DEV import DATASETS, TASKS

ICU_TASKS = ["readmission/icu/30d", "readmission/icu/same_hospital_stay"]


def _predicates(dataset: str) -> dict:
    return OmegaConf.to_container(OmegaConf.load(DATASETS[dataset]["predicates"]))["predicates"]


@pytest.mark.parametrize("task", ICU_TASKS)
def test_label_is_the_return(task: str):
    config = OmegaConf.to_container(OmegaConf.load(TASKS[task]["criteria_fp"]))
    assert config["windows"]["target"]["label"] == "icu_return"
    assert config["predicates"]["icu_return"] == {"expr": "or(icu_admission, icu_admission)"}


def test_only_eicu_names_its_returns():
    named = {d for d in DATASETS if DATASETS[d].get("predicates") and "icu_return" in _predicates(d)}
    assert {d for d in named if "eicu" not in d.lower()} == set()
    assert "eICU" in named


@pytest.mark.parametrize(
    ("code", "is_return"),
    [
        ("ICU_ADMISSION//Floor//readmit", True),
        ("ICU_ADMISSION//Emergency Department//admit", False),
        ("ICU_ADMISSION//ICU to SDU//stepdown/other", False),
        ("ICU_ADMISSION//ICU//transfer", False),
    ],
)
def test_eicu_stay_types(code: str, is_return: bool):
    predicates = _predicates("eICU")
    assert re.search(predicates["icu_admission"]["code"]["regex"], code)
    assert bool(re.search(predicates["icu_return"]["code"]["regex"], code)) is is_return
