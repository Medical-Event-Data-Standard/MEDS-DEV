"""The SNOMED concepts of EHRSHOT's diagnosis groups.

EHRSHOT records diagnoses as SNOMED concepts. The groups name a disease by ICD codes, so each needs every
concept that those codes map to in the OMOP vocabulary. The first lists kept a concept only if at least 20
patients have it, and counted as complete once they reached 90% of a group's patients: `type_2_diabetes` had
one concept, so a record of "polyneuropathy due to type 2 diabetes mellitus" was no diabetes. Nothing failed:
a predicate that misses concepts still extracts.

`ehrshot_snomed_groups.csv` holds, for each group, all concepts that its ICD-10-CM and ICD-9-CM codes map to
("Maps to", OHDSI Athena v5.0 29-AUG-26), whether the group counts them, and if not, why. A concept is left
out if its name does not say the disease. That was decided by name, and no clinician has reviewed it. The
table also holds the concepts that were in a group before although no ICD code of the group maps to them.
"""

import csv
import re
from collections import defaultdict
from pathlib import Path

import pytest
import yaml

from MEDS_DEV import DATASETS

DATASETS_CHECKED = ("EHRShot", "EHRShot-OMOP")

# The groups made from ICD codes stand below this comment, at the end of each predicates file.
MARK = "# Diagnosis groups as SNOMED concepts"

# group: a group that must hold all of its concepts
PART_OF = {
    "chronic_kidney_disease_stage_3": "chronic_kidney_disease_stage_3_or_higher",
    "chronic_kidney_disease_stage_4_or_higher": "chronic_kidney_disease_stage_3_or_higher",
    "chronic_myeloid_leukemia": "all_leukemia",
    "ischemic_stroke": "stroke",
    "paroxysmal_atrial_fibrillation": "atrial_fibrillation",
    "persistent_atrial_fibrillation": "atrial_fibrillation",
}

with (Path(__file__).parent / "ehrshot_snomed_groups.csv").open() as f:
    TABLE = list(csv.DictReader(f))


GROUPS = {}
for ds in DATASETS_CHECKED:
    text = DATASETS[ds]["predicates"].read_text()
    assert text.count(MARK) == 1
    GROUPS[ds] = yaml.safe_load("  " + text[text.index(MARK) :])


def concepts(dataset: str, predicate: str) -> set[str]:
    code = GROUPS[dataset][predicate]["code"]
    codes = code["any"] if isinstance(code, dict) else [code]
    return {m[1] for c in codes if (m := re.fullmatch(r"SNOMED//?(\d+)(?://start)?", c))}


@pytest.mark.parametrize("dataset", DATASETS_CHECKED)
def test_groups_hold_the_concepts_of_the_table(dataset: str):
    counted = defaultdict(set)
    for row in TABLE:
        counted[row["predicate"]] |= {row["concept"]} if row["counted"] == "yes" else set()

    wrong = {}
    for predicate, expected in counted.items():
        found = concepts(dataset, predicate)
        if found != expected:
            wrong[predicate] = {
                "missing": sorted(expected - found),
                "not in the table": sorted(found - expected),
            }
    assert not wrong, f"{dataset}: {wrong}"


@pytest.mark.parametrize("dataset", DATASETS_CHECKED)
def test_every_group_is_in_the_table(dataset: str):
    assert set(GROUPS[dataset]) == {row["predicate"] for row in TABLE}


def test_concepts_left_out_have_a_reason():
    assert all((row["counted"] == "yes") == (not row["reason"]) for row in TABLE)


@pytest.mark.parametrize("dataset", DATASETS_CHECKED)
@pytest.mark.parametrize(("part", "whole"), PART_OF.items())
def test_a_part_lies_in_the_whole(dataset: str, part: str, whole: str):
    assert concepts(dataset, part) <= concepts(dataset, whole)
