"""The ICD codes that diagnosis predicates name, compared between datasets.

The lists were generated from each dataset's own codes. INSPECT's had lost every code that has no subcodes
(COPD without ICD-9-CM 496, hepatitis C without ICD-10-CM B18.2), and with them, for 35 diagnoses, one whole
ICD edition. Nothing failed: a predicate that misses codes still extracts. What shows it is the same predicate
at another dataset, so these tests compare the datasets that are large enough to hold nearly every code.

The other datasets are not checked, only read: a list there names the codes that the dataset has, and whether
a code is missing or does not occur needs the dataset's code list. Only plain lists of codes are compared, not
regular expressions with ranges or nested groups.
"""

import re

import pytest
import yaml

from MEDS_DEV import DATASETS

CHECKED = ("INSPECT", "INSPECT-OMOP", "MIMIC-IV", "MIMIC-III-CareVue", "MOVER")
NOT_THE_DISEASE = "another disease in meaning, see the comment on the diagnosis groups in predicates.yaml"
INSPECT_ONLY = (
    "counted at INSPECT only: embolism after a procedure (415.11), fibrosis before October 2011 (516.3)"
)
ABSENT = "the dataset has no such code"
WHO_ONLY = "a WHO ICD-10 category that ICD-10-CM does not have (INSPIRE records WHO ICD-10)"

# (edition, code) that the same predicate names at another dataset and this one leaves out, with the reason.
EXCEPTIONS = {
    **{
        ds: {
            "cirrhosis": {("9", "5719"): NOT_THE_DISEASE},
            "diabetes_mellitus": {("10", "E14"): WHO_ONLY},
            "hypothyroidism": {("9", "2468"): NOT_THE_DISEASE},
            "pneumonia": {("9", "514"): NOT_THE_DISEASE},
        }
        for ds in ("INSPECT", "INSPECT-OMOP")
    },
    "MIMIC-IV": {
        "diabetes_mellitus": {("10", "E14"): WHO_ONLY},
        "pulmonary_embolism": {("9", "41511"): INSPECT_ONLY},
        "venous_thromboembolism_i26_i81_i82": {("9", "41511"): INSPECT_ONLY},
        "pulmonary_fibrosis": {("9", "5163"): INSPECT_ONLY},
        "aortic_stenosis": {("10", "Q253"): ABSENT},
        "blindness": {("9", "V410"): ABSENT},
        "diabetic_retinopathy": {
            ("10", code): ABSENT
            for code in ("E0832", "E0833", "E0834", "E0933", "E0935", "E1332", "E1333", "E1335")
        },
        "glaucoma": {("9", "36541"): ABSENT},
    },
    "MIMIC-III-CareVue": {"pulmonary_embolism": {("9", "41511"): INSPECT_ONLY}},
    "MOVER": {
        "pulmonary_embolism": {("9", "41511"): INSPECT_ONLY},
        "venous_thromboembolism_i26_i81_i82": {("9", "41511"): INSPECT_ONLY},
        "pulmonary_fibrosis": {("9", "5163"): INSPECT_ONLY},
        "blindness": {("9", "V410"): ABSENT},
        "glaucoma": {("9", "36541"): ABSENT},
    },
}


# "^(DIAGNOSIS//ICD//10CM//I10|DIAGNOSIS//ICD//9CM//(4010|4011))", also as INSPECT spells it
CODES = r"[A-Z0-9.\[\]\\$]+"
EDITION = rf"(?:[A-Z_]+//)?ICD(?://)?(9CM|10CM)//?({CODES}|\({CODES}(?:\|{CODES})*\))"
PLAIN_LIST = re.compile(rf"\^\(?{EDITION}(?:\|{EDITION})*\)?(?:\[\^/\]\*\(//start\)\?\$)?")


def icd_codes(predicate: dict) -> set[tuple[str, str]]:
    """The (edition, code) pairs of a plain list of ICD codes, codes without dots; empty for any other
    predicate.

    Examples:
        >>> sorted(icd_codes({"code": {"regex": "^(ICD10CM//I10|ICD9CM//(401|402[.]0))[^/]*(//start)?$"}}))
        [('10', 'I10'), ('9', '401'), ('9', '4020')]
        >>> icd_codes({"code": "DIAGNOSIS//sepsis"}), icd_codes({"code": {"regex": "^ICD9CM//272[0-4]"}})
        (set(), set())
    """
    code = predicate.get("code")
    regex = code.get("regex", "") if isinstance(code, dict) else ""
    if not PLAIN_LIST.fullmatch(regex):
        return set()
    return {
        (edition.removesuffix("CM"), re.sub(r"[\[\].\\$]", "", code))
        for edition, codes in re.findall(EDITION, regex)
        for code in codes.strip("()").split("|")
    }


def diagnosis_lists(dataset: str) -> dict[str, set[tuple[str, str]]]:
    """The ICD codes of each diagnosis predicate of a dataset.

    `fomoh_*` are concept sets of one publication, cut to each dataset's own codes.
    """
    predicates = yaml.safe_load(DATASETS[dataset]["predicates"].read_text())["predicates"]
    lists = {n: icd_codes(p) for n, p in predicates.items() if not n.startswith("fomoh_")}
    return {n: codes for n, codes in lists.items() if codes}


def names(codes: set[tuple[str, str]], wanted: tuple[str, str]) -> bool:
    """Whether a list names a code, itself or by a prefix of it."""
    return any(edition == wanted[0] and wanted[1].startswith(code) for edition, code in codes)


def missing_codes(dataset: str, lists: dict[str, dict[str, set[tuple[str, str]]]]) -> dict[tuple, list[str]]:
    """Codes that a predicate names at another dataset and not at ``dataset``, with the datasets that name
    them.

    An edition that ``dataset`` never uses is left out.
    """
    editions = {edition for codes in lists[dataset].values() for edition, _ in codes}
    out = {}
    for other, theirs in lists.items():
        for predicate, codes in lists[dataset].items():
            for code in theirs.get(predicate, set()) if other != dataset else ():
                if code[0] in editions and not names(codes, code):
                    out.setdefault((predicate, *code), []).append(other)
    return out


@pytest.fixture(scope="module")
def lists() -> dict[str, dict[str, set[tuple[str, str]]]]:
    return {ds: found for ds in DATASETS if (found := diagnosis_lists(ds))}


@pytest.mark.parametrize("dataset", CHECKED)
def test_lists_name_the_codes_that_other_datasets_name(dataset, lists):
    """A list leaves out a code that the same predicate names elsewhere only for a reason given above."""
    missing = missing_codes(dataset, lists)
    known = {(name, *code) for name, codes in EXCEPTIONS.get(dataset, {}).items() for code in codes}
    unexplained = {key: where for key, where in missing.items() if key not in known}
    assert not unexplained, (
        f"{dataset} leaves out codes that the same predicate names elsewhere: {unexplained}"
    )
    assert not (stale := known - missing.keys()), (
        f"{dataset}: no longer missing, remove the exception: {stale}"
    )


def test_a_dropped_code_without_subcodes_is_found():
    """The two ways the generated lists went wrong: a code without subcodes, and with it a whole edition."""
    lists = {
        "complete": {
            "copd": {("10", "J44"), ("9", "4912"), ("9", "496")},
            "gerd": {("10", "K21"), ("9", "53081")},
        },
        "dropped": {"copd": {("10", "J44"), ("9", "4912")}, "gerd": {("10", "K21")}},
    }
    assert missing_codes("dropped", lists) == {
        ("copd", "9", "496"): ["complete"],
        ("gerd", "9", "53081"): ["complete"],
    }
    assert not missing_codes("complete", lists)
