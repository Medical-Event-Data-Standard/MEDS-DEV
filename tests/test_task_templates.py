"""Task templates: what a row expands to, what is refused, and which rows become tasks."""

import re
import subprocess
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path

import polars as pl
import pytest
import yaml
from aces.config import TaskExtractorConfig
from yaml_to_disk import yaml_disk

from MEDS_DEV import DATASETS, TASKS
from MEDS_DEV.tasks import COLLECTIONS
from MEDS_DEV.tasks.templates import (
    check_collisions,
    code_rules,
    dump,
    find_collections,
    predicates_for_task,
    render_codes,
)
from tests.utils import run_command

TASKS_DIR = Path(str(files("MEDS_DEV.tasks")))

# new_diagnosis/after_discharge_30d_blackout, written as one template. `label` names the predicate; `followup`
# is the horizon less the 30 days of the gap.
BLACKOUT_TEMPLATE = """
metadata:
  description: >-
    First diagnosis of {{ name }} ({{ codes }}) within {{ horizon }} days of a hospital discharge,
    predicted at discharge. Patients with the outcome before the discharge or in the 30 days after it
    are excluded. The source draws one discharge per patient at random after the first five visits; here
    every discharge is a row. A record that ends before the target window is over is labelled negative.
    Source literature: Zhang et al. (2026). A multimodal and temporal foundation model for virtual
    patient representations at healthcare system scale.{{ sex_note }}
  links: "{{ links }}"
  contacts:
    - name: Robin van de Water
      github_username: rvandewater
  supported_datasets: "{{ supported_datasets }}"
predicates:
  hospital_discharge: ???
  "{{ label }}": ???
  death: {code: {regex: MEDS_DEATH.*}}
  "{{ label }}_history": {expr: "or({{ label }}, {{ label }})"}
patient_demographics: {"{{ sex }}": {code: {regex: "{{ sex_codes }}"}}}
trigger: hospital_discharge
windows:
  input:
    start: null
    end: trigger
    start_inclusive: true
    end_inclusive: true
    index_timestamp: end
    has: {"{{ label }}_history": "(None, 0)", death: "(None, 0)"}
  gap:
    start: trigger
    end: start + 30d
    start_inclusive: false
    end_inclusive: true
    has: {"{{ label }}": "(None, 0)"}
  target:
    start: gap.end
    end: start + {{ followup }}d
    start_inclusive: false
    end_inclusive: true
    label: "{{ label }}"
"""
_DESCRIPTION = re.compile(
    r"First diagnosis of (.+?) \((.*)\) within (\d+) days of .*? healthcare system scale\."
    r"(?: Only (female|male) patients are included\.)?"
)


def _day(year: int, month: int) -> datetime:
    return datetime(year, month, 1, tzinfo=UTC).replace(tzinfo=None)


def _read(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def test_template_reproduces_an_existing_family() -> None:
    """Each hand-written task of the family equals the expansion of its row, metadata included, and ACES reads
    both as the same configuration on a dataset that supports it."""
    folder = TASKS_DIR / "new_diagnosis" / "after_discharge_30d_blackout"
    written = {fp.stem: _read(fp) for fp in sorted(folder.glob("*.yaml"))}
    # One template has one structure, except for keys that a row can leave out: the sex of the 6 sex-specific
    # cancers. Left out: 5 tasks without a `_history` predicate, one of which is all_cause_mortality_365d.
    written = {
        key: config
        for key, config in written.items()
        if any(p.endswith("_history") for p in config["predicates"])
    }
    rows = []
    for key, config in written.items():
        metadata = config["metadata"]
        name, codes, horizon, sex = _DESCRIPTION.fullmatch(metadata["description"]).groups()
        rows.append(
            {
                "sex": sex,
                "sex_note": f" Only {sex} patients are included." if sex else "",
                **({"sex_codes": config["patient_demographics"][sex]["code"]["regex"]} if sex else {}),
                "key": key,
                "name": name,
                "codes": codes,
                "horizon": int(horizon),
                "followup": int(horizon) - 30,
                "label": config["windows"]["target"]["label"],
                "links": metadata["links"],
                "supported_datasets": metadata["supported_datasets"],
            }
        )
    tree = {"family/template.yml": yaml.safe_load(BLACKOUT_TEMPLATE), "family/table.yml": {"rows": rows}}
    with yaml_disk(tree) as d:
        expanded = find_collections(d)["family"].tasks()
        assert len(expanded) == len(written) >= 70
        for key, config in written.items():
            assert expanded[f"family/{key}"] == config, key
            # What ACES reads is the text, so compare that too.
            fp = d / "expanded.yaml"
            fp.write_text(dump(expanded[f"family/{key}"]))
            predicates = d / "predicates.yaml"
            label = config["windows"]["target"]["label"]
            stub = {"hospital_discharge": {"code": "D"}, label: {"code": "X"}}
            predicates.write_text(dump({"predicates": stub}))
            assert TaskExtractorConfig.load(fp, predicates) == TaskExtractorConfig.load(
                folder / f"{key}.yaml", predicates
            ), key


@pytest.mark.parametrize(
    ("template", "row", "message"),
    [
        ({"trigger": "{{ missing }}"}, {}, "c/a: placeholder 'missing' is not a column of the table"),
        ({"trigger": "{{ key }"}, {}, "c/a: malformed placeholder in '{{ key }'"),
        ({"trigger": "{{ key }}"}, {"extra": 1}, r"c: the template uses no column \['extra'\]"),
    ],
)
def test_bad_placeholders(template: dict, row: dict, message: str) -> None:
    table = {"rows": [{"key": "a", "supported_datasets": ["MIMIC-IV"], **row}]}
    tree = {"c/template.yml": template, "c/table.yml": table}
    with yaml_disk(tree) as d, pytest.raises(ValueError, match=message):
        find_collections(d)["c"].tasks()


def test_a_row_and_a_task_file_cannot_share_a_name() -> None:
    table = {"rows": [{"key": "a", "supported_datasets": ["MIMIC-IV"]}]}
    tree = {"c/template.yml": {"trigger": "x"}, "c/table.yml": table, "c/a.yaml": {"trigger": "x"}}
    message = "both a row of c/table.yml and a task file"
    with yaml_disk(tree) as d, pytest.raises(ValueError, match=message):
        check_collisions(d, find_collections(d))


def test_registered_rows() -> None:
    """Rows with a dataset are tasks like any other; rows with a status are not registered."""
    for name, collection in COLLECTIONS.items():
        assert {t for t, entry in TASKS.items() if entry["collection"] == name} == set(collection.tasks())
        assert not {f"{name}/{key}" for key in collection.unlisted} & set(TASKS)
        for task, config in collection.tasks(unlisted=True).items():
            if task in TASKS:
                assert _read(TASKS[task]["criteria_fp"]) == config
                assert TASKS[task]["metadata"].supported_datasets == config["metadata"]["supported_datasets"]


def test_template_tasks_load_on_every_supported_dataset(tmp_path: Path) -> None:
    """Every listed dataset can write the codes of the row, and ACES can read the result."""
    rules = {name: code_rules(_read(dataset["predicates"])) for name, dataset in DATASETS.items()}
    for task, entry in TASKS.items():
        if entry["collection"]:
            for dataset in entry["metadata"].supported_datasets:
                for predicate, codes in (entry["metadata"].predicate_codes or {}).items():
                    assert render_codes(codes, rules[dataset]), (
                        f"{dataset} has no code for {predicate} of {task}"
                    )
    first = {entry["collection"]: task for task, entry in reversed(TASKS.items()) if entry["collection"]}
    for task in first.values():
        entry = TASKS[task]
        for dataset in entry["metadata"].supported_datasets:
            fp = predicates_for_task(
                entry["metadata"].predicate_codes,
                DATASETS[dataset]["predicates"],
                tmp_path / "predicates.yaml",
            )
            TaskExtractorConfig.load(entry["criteria_fp"], fp)


def test_unlisted_row_runs_on_a_local_dataset(tmp_path: Path) -> None:
    """A tracked row without a supported dataset can be extracted from local data whose predicates file has
    code rules, or defines the predicate."""
    name, key = next((n, k) for n, c in COLLECTIONS.items() for k in c.unlisted)
    row = COLLECTIONS[name].unlisted[key]
    data = tmp_path / "meds" / "data" / "train"
    data.mkdir(parents=True)
    events = [
        (1, _day(2020, 1), "DISCHARGE"),
        (1, _day(2020, 6), f"ICD10CM/{row['icd10cm'][0]}9"),
        (2, _day(2020, 1), "DISCHARGE"),
        (2, _day(2020, 6), "ICD10CM/X99"),
        (3, _day(2019, 1), f"ICD10CM/{row['icd10cm'][0]}"),
        (3, _day(2020, 1), "DISCHARGE"),
    ]
    schema = {"subject_id": pl.Int64, "time": pl.Datetime("us"), "code": pl.String}
    frame = pl.DataFrame(events, schema=schema, orient="row")
    frame.with_columns(numeric_value=pl.lit(None, pl.Float32)).write_parquet(data / "0.parquet")
    predicates = {
        "metadata": {"code_rules": {"icd10cm": {"regex": "^ICD10CM/({codes})", "dots": False}}},
        "predicates": {"hospital_discharge": {"code": "DISCHARGE"}},
    }
    (tmp_path / "local.yaml").write_text(dump(predicates))
    run_command(
        "meds-dev-task",
        test_name="An unlisted row on a local dataset",
        hydra_kwargs={
            "task": f"{name}/{key}",
            "dataset": "my_hospital",
            "dataset_dir": str(tmp_path / "meds"),
            "dataset_predicates_path": str(tmp_path / "local.yaml"),
            "output_dir": str(tmp_path / "labels"),
        },
    )
    labels = pl.read_parquet(tmp_path / "labels" / "**" / "*.parquet").sort("subject_id")
    assert dict(zip(labels["subject_id"], labels["boolean_value"], strict=True)) == {1: True, 2: False}


def test_expand_cli(tmp_path: Path) -> None:
    subprocess.run(["meds-dev-expand-task-templates", "--output_dir", str(tmp_path)], check=True)
    written = {fp.relative_to(tmp_path).with_suffix("").as_posix() for fp in tmp_path.rglob("*.yaml")}
    assert written == {t for t, entry in TASKS.items() if entry["collection"]}


@pytest.mark.parametrize("name", COLLECTIONS)
def test_history_covers_the_outcome(name: str) -> None:
    """The wider ICD-9-CM list of the history predicate holds every code of the outcome."""
    for row in COLLECTIONS[name].rows:
        assert all(code.startswith(tuple(row["icd9cm_history"])) for code in row["icd9cm"]), row["key"]


@pytest.mark.parametrize(
    ("name", "female", "male", "one_sex"),
    [
        ("delphi_1y", {"e28", "n73", "n81", "n95"}, {"e29", "n43", "n48", "n50"}, r"[cdefn]\d\d"),
        (
            "steinfeldt_1y",
            {"gynecological_cancer"},
            {"acute_prostatitis"},
            "gynecological_cancer|acute_prostatitis",
        ),
    ],
)
def test_sex_restriction(name: str, female: set[str], male: set[str], one_sex: str) -> None:
    """The tasks on the genital organs are for one sex; diseases of both sexes are for all patients.

    `one_sex` matches the only rows that may have a restriction.
    """
    tasks = COLLECTIONS[f"new_diagnosis/after_discharge/{name}"].tasks(unlisted=True)
    sexes = {task.rsplit("/", 1)[1]: list(t.get("patient_demographics", {})) for task, t in tasks.items()}
    assert {sexes[key][0] for key in female} == {"female"}
    assert {sexes[key][0] for key in male} == {"male"}
    assert all(sexes[key] == [] for key in sexes if not re.fullmatch(one_sex, key))
