"""End-to-end CLI tests for ``MEDS_DEV.web``.

The doctests in ``aggregate_results.py``, ``collate_entities.py`` and ``collate_api.py`` cover happy paths,
error paths, and the log-output contract (via pytest's ``caplog`` fixture, injected into the doctest
namespace). This file holds the subprocess-based CLI tests, which can't live in doctests without bloating
them with shell setup, and checks of the website JSON collated from this repository itself.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from yaml_to_disk import yaml_disk

from MEDS_DEV import DATASETS, MODELS, TASKS
from MEDS_DEV.web.aggregate_results import aggregate_results
from MEDS_DEV.web.collate_api import collate_api
from MEDS_DEV.web.collate_entities import collate_docs
from MEDS_DEV.web.count_badges import count_entities
from MEDS_DEV.web.task_figures import find_tasks

REPO_DIR = Path(__file__).resolve().parents[1]

# The website shows the tasks of a template under the name of their folder.
SHOWN_TASKS = {task["collection"] or name for name, task in TASKS.items()}

ISSUE_BODY = """Hi! Here's my result.

```json
{
  "dataset": "MIMIC-IV",
  "task": "mortality/in_icu/first_24h",
  "model": "random_predictor",
  "timestamp": "2025-01-01T00:00:00",
  "result": {"acc": 0.85, "auc": NaN},
  "version": "v0.1.0"
}
```

Thanks!"""


def _assert_canonical_result_written(out_fp) -> None:
    """Shared assertions for the three body-source variants below."""
    written = json.loads(out_fp.read_text())
    assert written["dataset"] == "MIMIC-IV"
    assert written["task"] == "mortality/in_icu/first_24h"
    assert written["model"] == "random_predictor"
    # NaN is sanitized to None on the way through Result.to_json:
    assert written["result"] == {"acc": 0.85, "auc": None}
    # On-disk JSON is strict (no bare NaN tokens):
    assert "NaN" not in out_fp.read_text()


def test_collate_entities_cli() -> None:
    """``meds-dev-collate-entities`` writes the four manifests; their contents match the source tree
    deterministically."""
    tree = {
        "repo/src/MEDS_DEV/": {
            "datasets/MIMIC-IV/dataset.yaml": {"metadata": {"description": "foo"}},
            "tasks/mortality/first_24h.yaml": {"predicates": {"a": "b"}},
            "models/rp/model.yaml": {"metadata": {"description": "rp"}},
        }
    }
    with yaml_disk(tree) as d:
        out = d / "out"
        result = subprocess.run(
            [
                "meds-dev-collate-entities",
                "--repo_dir",
                str(d / "repo"),
                "--output_dir",
                str(out),
                "--do_overwrite",
            ],
            check=True,
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0
        assert {p.name for p in out.iterdir()} == {"datasets.json", "tasks.json", "models.json", "docs.json"}
        assert json.loads((out / "docs.json").read_text()) == {}

        assert json.loads((out / "datasets.json").read_text()) == {
            "MIMIC-IV": {
                "name": "MIMIC-IV",
                "data": {"type": "dataset", "entity": {"metadata": {"description": "foo"}}},
                "children": [],
            }
        }
        assert json.loads((out / "tasks.json").read_text()) == {
            "mortality/first_24h": {
                "name": "mortality/first_24h",
                "data": {"type": "task", "entity": {"predicates": {"a": "b"}}},
                "children": [],
            }
        }
        assert json.loads((out / "models.json").read_text()) == {
            "rp": {
                "name": "rp",
                "data": {"type": "model", "entity": {"metadata": {"description": "rp"}}},
                "children": [],
            }
        }


def test_collate_docs_on_repo() -> None:
    """``docs.json`` for this repository holds its non-entity markdown pages, keyed and sorted by path."""
    docs = collate_docs(REPO_DIR)

    assert list(docs) == sorted(docs)
    for key in ("README.md", "CONTRIBUTORS.md", "templates/dataset.md", "src/MEDS_DEV/evaluation/README.md"):
        assert key in docs
    # Empty templates are skipped, and entity READMEs are left to the entity manifests.
    assert "templates/task.md" not in docs
    entity_prefixes = ("src/MEDS_DEV/datasets/", "src/MEDS_DEV/tasks/", "src/MEDS_DEV/models/")
    assert not [k for k in docs if k.startswith(entity_prefixes)]

    for key, page in docs.items():
        assert set(page) == {"path", "title", "markdown"}
        assert page["path"] == key
        assert page["markdown"] == (REPO_DIR / key).read_text()
        assert page["title"]
    assert docs["CONTRIBUTORS.md"]["title"] == "Contributors Guide"


SECTION_KINDS = {
    "text",
    "parameters",
    "other_parameters",
    "attributes",
    "raises",
    "returns",
    "yields",
    "receives",
    "warns",
    "examples",
    "admonition",
}
MEMBER_KEYS = {"kind", "name", "path", "lineno", "endlineno", "signature", "docstring", "members"}


def _check_docstring(docstring: dict | None) -> None:
    if docstring is None:
        return
    assert set(docstring) == {"sections"}
    for section in docstring["sections"]:
        kind = section["kind"]
        assert kind in SECTION_KINDS
        if kind == "text":
            assert set(section) == {"kind", "text"}
            assert isinstance(section["text"], str)
        elif kind == "examples":
            assert set(section) == {"kind", "items"}
            for item in section["items"]:
                assert set(item) == {"kind", "text"}
                assert item["kind"] in {"text", "code"}
        elif kind == "admonition":
            assert set(section) == {"kind", "title", "text"}
        else:
            assert set(section) == {"kind", "items"}
            for item in section["items"]:
                assert set(item) == {"name", "annotation", "description"}
                assert isinstance(item["description"], str)


def _check_member(member: dict, parent_path: str) -> None:
    assert set(member) == MEMBER_KEYS
    assert member["kind"] in {"class", "function", "attribute"}
    assert not member["name"].startswith("_")
    assert member["path"] == f"{parent_path}.{member['name']}"
    assert isinstance(member["signature"], str)
    assert member["signature"].startswith(member["name"])
    _check_docstring(member["docstring"])
    if member["kind"] != "class":
        assert member["members"] == []
    linenos = [m["lineno"] for m in member["members"]]
    assert linenos == sorted(linenos)
    for child in member["members"]:
        assert child["kind"] in {"function", "attribute"}
        _check_member(child, member["path"])


def test_collate_api_on_repo() -> None:
    """``api.json`` for this repository matches the schema the website renders."""
    api = collate_api(REPO_DIR)

    assert set(api) == {"package", "modules"}
    assert api["package"] == "MEDS_DEV"
    paths = [m["path"] for m in api["modules"]]
    assert paths == sorted(paths)
    assert len(paths) == len(set(paths))

    for module in api["modules"]:
        assert set(module) == {"kind", "path", "file", "docstring", "members"}
        assert module["kind"] == "module"
        assert (REPO_DIR / module["file"]).is_file()
        assert not Path(module["file"]).is_absolute()
        _check_docstring(module["docstring"])
        linenos = [m["lineno"] for m in module["members"]]
        assert linenos == sorted(linenos)
        for member in module["members"]:
            _check_member(member, module["path"])

    # The package, its modules and ``__main__`` modules are in; per-entity scripts and folders are not.
    for expected in ("MEDS_DEV", "MEDS_DEV.utils", "MEDS_DEV.models.steps", "MEDS_DEV.datasets.__main__"):
        assert expected in paths
    assert "MEDS_DEV.web.collate_api" in paths
    assert not [p for p in paths if "MIMIC-IV" in p or "cehrbert" in p]
    assert all(len(Path(m["file"]).parts) <= 4 for m in api["modules"])

    utils = next(m for m in api["modules"] if m["path"] == "MEDS_DEV.utils")
    members = {m["name"]: m for m in utils["members"]}
    # Imported names are not members of the module that imports them.
    assert "Path" not in members
    temp_env = members["temp_env"]
    assert temp_env["kind"] == "function"
    assert temp_env["signature"].startswith("temp_env(cfg: DictConfig")
    sections = {s["kind"]: s for s in temp_env["docstring"]["sections"]}
    assert "parameters" in sections
    assert [i["name"] for i in sections["parameters"]["items"]][:1] == ["cfg"]


def test_collate_api_cli() -> None:
    """``meds-dev-collate-api`` writes ``api.json`` for the repository it is pointed at."""
    tree = {"repo/src/MEDS_DEV/__init__.py": '"""The package."""\n'}
    with yaml_disk(tree) as d:
        out = d / "out"
        subprocess.run(
            ["meds-dev-collate-api", "--repo_dir", str(d / "repo"), "--output_dir", str(out)],
            check=True,
            capture_output=True,
            text=True,
        )
        assert json.loads((out / "api.json").read_text()) == {
            "package": "MEDS_DEV",
            "modules": [
                {
                    "kind": "module",
                    "path": "MEDS_DEV",
                    "file": "src/MEDS_DEV/__init__.py",
                    "docstring": {"sections": [{"kind": "text", "text": "The package."}]},
                    "members": [],
                }
            ],
        }


def test_write_count_badges_cli() -> None:
    """``meds-dev-write-count-badges`` writes one shields.io endpoint badge per entity count."""
    tree = {
        "repo/src/MEDS_DEV/": {
            "datasets/MIMIC-IV/dataset.yaml": {"metadata": {"description": "foo"}},
            "datasets/eICU/dataset.yaml": {"metadata": {"description": "bar"}},
            "tasks/mortality/first_24h.yaml": {"predicates": {"a": "b"}},
            "models/rp/model.yaml": {"metadata": {"description": "rp"}},
        }
    }
    with yaml_disk(tree) as d:
        out = d / "badges"
        result = subprocess.run(
            ["meds-dev-write-count-badges", "--repo_dir", str(d / "repo"), "--output_dir", str(out)],
            check=True,
            capture_output=True,
            text=True,
        )

        assert json.loads(result.stdout) == {"datasets": 2, "tasks": 1, "models": 1}
        assert {p.name for p in out.iterdir()} == {"datasets.json", "tasks.json", "models.json"}
        assert json.loads((out / "datasets.json").read_text()) == {
            "schemaVersion": 1,
            "label": "datasets",
            "message": "2",
            "color": "blue",
        }


def test_count_badges_match_registries() -> None:
    """The badge counts of this repository equal the sizes of the ``DATASETS``, ``TASKS`` and ``MODELS``
    registries, so the README badges count what MEDS-DEV registers (the tasks of a template count as one)."""
    assert count_entities(REPO_DIR) == {
        "datasets": len(DATASETS),
        "tasks": len(SHOWN_TASKS),
        "models": len(MODELS),
    }


def test_every_task_renders_with_taskviz(tmp_path) -> None:
    """Every registered task can be drawn by Taskviz, so its figure is published on the website.

    A task that fails here would be missing from ``_web/task_figures/``; see ``MEDS_DEV.web.task_figures``.
    """
    repo_dir = Path(__file__).resolve().parents[1]
    assert set(find_tasks(repo_dir)) == SHOWN_TASKS

    out = tmp_path / "task_figures"
    result = subprocess.run(
        ["meds-dev-render-task-figures", "--repo_dir", str(repo_dir), "--output_dir", str(out)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr

    index = json.loads((out / "index.json").read_text())
    assert json.loads(result.stdout) == sorted(SHOWN_TASKS)
    assert set(index) == SHOWN_TASKS
    for name, files in index.items():
        assert set(files) == {"figure", "figure_light", "figure_dark", "windows", "predicates"}
        for rel in files.values():
            assert (out / rel).is_file(), f"{name}: missing {rel}"
        assert (out / files["figure"]).read_text().startswith("<svg")


def test_aggregate_results_cli() -> None:
    """``meds-dev-aggregate-results`` writes all results to a single aggregated file."""
    a, b, c = sorted(MODELS)[:3]
    tree = {
        "_results/": {
            "42/result.json": {"model": a, "score": 0.91},
            "43/result.json": {"model": b, "score": 0.85},
            "44/result.json": {"model": c, "score": 0.78},
        }
    }
    with yaml_disk(tree) as d:
        out = d / "all_results.json"
        result = subprocess.run(
            [
                "meds-dev-aggregate-results",
                "--input_dir",
                str(d / "_results"),
                "--output_path",
                str(out),
            ],
            check=True,
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0
        assert json.loads(out.read_text()) == {
            "42": {"model": a, "score": 0.91},
            "43": {"model": b, "score": 0.85},
            "44": {"model": c, "score": 0.78},
        }


def test_aggregate_results_sanitizes_legacy_nan(tmp_path) -> None:
    """Legacy non-standard JSON is rewritten as strict JSON."""
    input_dir = tmp_path / "_results" / "42"
    input_dir.mkdir(parents=True)
    (input_dir / "result.json").write_text('{"metric": NaN}')
    output = tmp_path / "all_results.json"
    output.write_text('{"old": {"metric": NaN}}')

    aggregate_results(input_dir.parent, output)

    assert "NaN" not in output.read_text()
    assert json.loads(output.read_text()) == {"42": {"metric": None}, "old": {"metric": None}}


def test_aggregate_results_skips_removed_tasks(tmp_path, caplog) -> None:
    """By default, results for a task, model or dataset not in the installed package, or for a dataset the
    task does not support, are left out and logged."""
    task, entry = next(
        (t, e) for t, e in sorted(TASKS.items()) if e["metadata"] and e["metadata"].supported_datasets
    )
    supported = entry["metadata"].supported_datasets
    unsupported = next((d for d in sorted(DATASETS) if d not in supported), None)
    model = sorted(MODELS)[0]
    kept = {"task": task, "model": model, "dataset": supported[0]}
    cases = {
        "1": kept,
        "2": {**kept, "task": "removed_family/no_longer_a_task"},
        "3": {**kept, "model": "no_longer_a_model"},
        "4": {**kept, "dataset": "no_longer_a_dataset"},
    }
    if unsupported is not None:
        cases["5"] = {**kept, "dataset": unsupported}
    for key, result in cases.items():
        (tmp_path / "_results" / key).mkdir(parents=True)
        (tmp_path / "_results" / key / "result.json").write_text(json.dumps(result))
    output = tmp_path / "all_results.json"

    with caplog.at_level("WARNING", logger="MEDS_DEV.web.aggregate_results"):
        aggregate_results(tmp_path / "_results", output, do_overwrite=True)

    assert json.loads(output.read_text()) == {"1": kept}
    assert "Skipping 2: task 'removed_family/no_longer_a_task' is no longer a MEDS-DEV task" in caplog.text
    assert "Skipping 3: model 'no_longer_a_model' is no longer a MEDS-DEV model" in caplog.text
    assert "Skipping 4: dataset 'no_longer_a_dataset' is no longer a MEDS-DEV dataset" in caplog.text
    if unsupported is not None:
        assert f"Skipping 5: dataset {unsupported!r} is no longer supported by task {task!r}" in caplog.text


def test_process_submission_cli_issue_body_arg() -> None:
    """``--issue_body`` (direct string): extract → validate → canonical JSON."""
    with yaml_disk({".gitkeep": ""}) as d:
        out = d / "result.json"
        subprocess.run(
            [
                "meds-dev-process-submission",
                "--issue_body",
                ISSUE_BODY,
                "--result_fp",
                str(out),
                "--do_overwrite",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        _assert_canonical_result_written(out)


def test_process_submission_cli_issue_body_fp() -> None:
    """``--issue_body_fp``: read body from a file, then extract → validate → canonical JSON."""
    with yaml_disk({"body.md": ISSUE_BODY}) as d:
        out = d / "result.json"
        subprocess.run(
            [
                "meds-dev-process-submission",
                "--issue_body_fp",
                str(d / "body.md"),
                "--result_fp",
                str(out),
                "--do_overwrite",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        _assert_canonical_result_written(out)


def test_process_submission_cli_stdin() -> None:
    """Stdin fallback: with no body flag, the CLI reads the body from stdin when it is piped."""
    with yaml_disk({".gitkeep": ""}) as d:
        out = d / "result.json"
        subprocess.run(
            ["meds-dev-process-submission", "--result_fp", str(out), "--do_overwrite"],
            input=ISSUE_BODY,
            check=True,
            capture_output=True,
            text=True,
        )
        _assert_canonical_result_written(out)


def test_process_submission_main_errors_without_body(monkeypatch, tmp_path) -> None:
    """No body flag + stdin attached to a tty → ``parser.error`` and ``SystemExit``."""
    from MEDS_DEV.web.process_submission import main

    monkeypatch.setattr(
        sys, "argv", ["meds-dev-process-submission", "--result_fp", str(tmp_path / "out.json")]
    )
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    with pytest.raises(SystemExit):
        main()


BATCH_BODY = """A grid of results.

```json
[
  {"dataset": "MIMIC-IV", "task": "mortality/in_icu/first_24h", "model": "random_predictor",
   "timestamp": "2025-01-01T00:00:00", "result": {"auc": 0.5}, "version": "v0.1.0"},
  {"dataset": "MIMIC-IV", "task": "mortality/in_icu/first_24h", "model": "meds_tab/large",
   "timestamp": "2025-01-01T00:00:00", "result": {"auc": NaN}, "version": "v0.1.0"}
]
```
"""


def test_process_submission_batch_then_aggregate(tmp_path) -> None:
    """A batch issue writes ``_results/<issue>/<k>/result.json``; aggregation keys them ``<issue>/<k>`` next
    to single-result issues, which keep their ``<issue>`` key."""
    results = tmp_path / "_results"
    (results / "41").mkdir(parents=True)
    (results / "41" / "result.json").write_text('{"model": "random_predictor"}')
    out = subprocess.run(
        [
            "meds-dev-process-submission",
            "--issue_body",
            BATCH_BODY,
            "--output_dir",
            str(results / "42"),
            "--do_overwrite",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "Wrote 2 validated result(s)." in out.stdout
    assert sorted(p.relative_to(results).as_posix() for p in results.rglob("result.json")) == [
        "41/result.json",
        "42/0/result.json",
        "42/1/result.json",
    ]
    assert json.loads((results / "42" / "1" / "result.json").read_text())["result"] == {"auc": None}

    aggregate_results(results, tmp_path / "all_results.json")
    agg = json.loads((tmp_path / "all_results.json").read_text())
    assert sorted(agg) == ["41", "42/0", "42/1"]
    assert [agg["42/0"]["model"], agg["42/1"]["model"]] == ["random_predictor", "meds_tab/large"]


def test_process_submission_output_dir_single_and_relabel(tmp_path) -> None:
    """``--output_dir`` with one result writes ``DIR/result.json``; re-labelling with a batch body and
    ``do_overwrite`` replaces it without leaving the old file behind; without it, nothing is replaced."""
    from MEDS_DEV.web.process_submission import process_submission

    d = tmp_path / "_results" / "7"
    assert process_submission(ISSUE_BODY, output_dir=d) == 1
    _assert_canonical_result_written(d / "result.json")
    with pytest.raises(FileExistsError):
        process_submission(BATCH_BODY, output_dir=d)
    assert process_submission(BATCH_BODY, output_dir=d, do_overwrite=True) == 2
    written = sorted(p.relative_to(d).as_posix() for p in d.rglob("result.json"))
    assert written == ["0/result.json", "1/result.json"]


def test_process_submission_batch_is_all_or_nothing(tmp_path) -> None:
    """An invalid entry, or a batch passed to ``result_fp``, writes nothing."""
    from MEDS_DEV.web.process_submission import process_submission

    bad = BATCH_BODY.replace('"model": "meds_tab/large",', "")
    with pytest.raises(ValueError, match="Batch entry 1 is not a valid result"):
        process_submission(bad, output_dir=tmp_path / "8")
    assert not (tmp_path / "8").exists()
    with pytest.raises(ValueError, match="needs output_dir"):
        process_submission(BATCH_BODY, result_fp=tmp_path / "r.json")
    assert not (tmp_path / "r.json").exists()
