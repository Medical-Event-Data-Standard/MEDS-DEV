"""Tests of the cohort checks in result packaging and submission processing.

Every cohort here is synthetic (made-up subject IDs and labels). The hosted examples under ``cohort_stats/``
come from the open MIMIC-IV and eICU-CRD demos, so they are filed under the demos' names (``MIMIC-IV-demo``).
"""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import polars as pl
import pytest

from MEDS_DEV import DATASETS, TASKS
from MEDS_DEV.datasets import DEMO_DATASETS
from MEDS_DEV.results import Result
from MEDS_DEV.results.__main__ import MAX_SIZE_KB
from MEDS_DEV.results.cohort_stats import (
    check_block,
    cohort_block_for_result,
    compact_block,
    default_cohort_stats_dir,
    hosted_stats_fp,
)
from MEDS_DEV.web.process_submission import COHORT_FLAG_PREFIX, process_submission

REPO_DIR = Path(__file__).resolve().parents[1]
DATASET, TASK, MODEL, VERSION = "MIMIC-IV", "mortality/in_icu/first_24h", "random_predictor", "9.9:synthetic"


def hosted_files() -> list[Path]:
    return sorted((REPO_DIR / "cohort_stats").rglob("*.json"))


def test_default_cohort_stats_dir_is_the_checkout_folder():
    assert default_cohort_stats_dir() == REPO_DIR / "cohort_stats"
    assert hosted_files(), "The example stats file should be there."


@pytest.mark.parametrize("fp", hosted_files(), ids=lambda fp: fp.relative_to(REPO_DIR).as_posix())
def test_hosted_stats_file_is_placed_by_its_content(fp: Path):
    """A hosted file sits at <MEDS-DEV dataset>/<dataset version>/<MEDS-DEV task>.json and records the sha256
    of a task definition; it carries no other digest."""
    doc = json.loads(fp.read_text())
    dataset = fp.relative_to(REPO_DIR / "cohort_stats").parts[0]
    assert dataset in DATASETS or dataset in DEMO_DATASETS
    assert doc["task"]["name"] in TASKS
    assert DEMO_DATASETS.get(dataset, dataset) in TASKS[doc["task"]["name"]]["metadata"].supported_datasets
    expected = hosted_stats_fp(
        REPO_DIR / "cohort_stats", dataset, doc["dataset"]["dataset_version"], doc["task"]["name"]
    )
    assert fp == expected
    compact_block(doc)  # has the fields a result's block is compared on

    def keys(obj, prefix=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                yield f"{prefix}{k}"
                yield from keys(v, f"{prefix}{k}.")

    digest_words = {"sha", "sha1", "sha256", "digest", "hash", "md5", "checksum"}
    digests = [k for k in keys(doc) if digest_words & set(k.lower().split(".")[-1].split("_"))]
    assert digests == ["task.config_sha256"]


def build_cohort(
    root: Path, n_subjects: int = 400, positive_every: int = 5, version: str = VERSION
) -> tuple[Path, Path]:
    """A synthetic label set and a MEDS dataset's metadata: one sample per subject, a quarter held out."""
    ids = [9_000_000 + i for i in range(n_subjects)]
    labels_dir, dataset_dir = root / "labels", root / "meds"
    for split in ("train", "held_out"):
        (labels_dir / split).mkdir(parents=True)
    (dataset_dir / "metadata").mkdir(parents=True)
    splits = ["held_out" if i % 4 == 0 else "train" for i in range(n_subjects)]
    labels = pl.DataFrame(
        {
            "subject_id": ids,
            "prediction_time": [datetime(2015, 1, 1)] * n_subjects,  # noqa: DTZ001
            "boolean_value": [i % positive_every == 0 for i in range(n_subjects)],
            "split": splits,
        }
    )
    for split in ("train", "held_out"):
        labels.filter(pl.col("split") == split).drop("split").write_parquet(labels_dir / split / "0.parquet")
    labels.select("subject_id", "split").write_parquet(dataset_dir / "metadata" / "subject_splits.parquet")
    (dataset_dir / "metadata" / "dataset.json").write_text(
        json.dumps({"dataset_name": DATASET, "dataset_version": version})
    )
    return labels_dir, dataset_dir


@pytest.fixture
def cohort(tmp_path: Path) -> tuple[Path, Path]:
    pytest.importorskip("meds_summary_stats.cohort")
    return build_cohort(tmp_path / "cohort")


@pytest.fixture
def hosted_dir(tmp_path: Path, cohort: tuple[Path, Path]) -> Path:
    """A cohort_stats directory that hosts the stats of the synthetic cohort."""
    from meds_summary_stats.cohort import extract_cohort_stats, write_cohort_stats

    stats = extract_cohort_stats(*cohort, task_config=TASKS[TASK]["criteria_fp"], task_name=TASK)
    root = tmp_path / "cohort_stats"
    write_cohort_stats(stats, hosted_stats_fp(root, DATASET, VERSION, TASK))
    return root


def test_block_of_matching_cohort(cohort, hosted_dir):
    block = cohort_block_for_result(DATASET, TASK, *cohort, cohort_stats_dir=hosted_dir)
    assert block["dataset"] == {"dataset_version": VERSION}
    assert block["counts"]["n_subjects"] == 400
    assert block["splits"]["by_split"]["held_out"] == {
        "n_samples": 100,
        "n_subjects": 100,
        "n_positive": 20,
        "prevalence": 0.2,
    }
    assert check_block(block, DATASET, TASK, hosted_dir) is None


def test_unhosted_cohort_is_packaged_unchecked(cohort, tmp_path, caplog):
    with caplog.at_level("WARNING"):
        block = cohort_block_for_result(DATASET, TASK, *cohort, cohort_stats_dir=tmp_path / "empty")
    assert "the cohort was not checked" in caplog.text
    assert block["counts"]["n_samples"] == 400


def test_filtered_cohort_fails_packaging(tmp_path, hosted_dir):
    """A cohort that lost a tenth of its subjects is not the hosted cohort."""
    filtered = build_cohort(tmp_path / "filtered", n_subjects=360)
    with pytest.raises(ValueError, match="does not match the hosted cohort stats") as e:
        cohort_block_for_result(DATASET, TASK, *filtered, cohort_stats_dir=hosted_dir)
    assert "counts.n_subjects: expected 400, got 360" in str(e.value)


def test_stale_task_definition_fails_packaging(cohort, hosted_dir):
    """Stats hosted for another version of the task definition do not match, whatever the counts."""
    fp = hosted_stats_fp(hosted_dir, DATASET, VERSION, TASK)
    doc = json.loads(fp.read_text())
    doc["task"]["config_sha256"] = "0" * 64
    fp.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match=r"task\.config_sha256"):
        cohort_block_for_result(DATASET, TASK, *cohort, cohort_stats_dir=hosted_dir)


def run_pack(tmp_path: Path, **kwargs) -> subprocess.CompletedProcess:
    evaluation_fp = tmp_path / "results.json"
    evaluation_fp.write_text(json.dumps({"samples_equally_weighted": {"roc_auc_score": 0.5}}))
    cmd = [
        "meds-dev-pack-result",
        f"evaluation_fp={evaluation_fp}",
        f"dataset={kwargs.pop('dataset', DATASET)}",
        f"task={TASK}",
        f"model={MODEL}",
        f"result_fp={tmp_path / 'result.json'}",
        "do_overwrite=True",
        *(f"{k}={v}" for k, v in kwargs.items()),
    ]
    return subprocess.run(cmd, check=False, capture_output=True, text=True)


def test_pack_result_without_cohort_keys_is_unchanged(tmp_path):
    out = run_pack(tmp_path)
    assert out.returncode == 0, out.stderr
    assert "cohort_stats" not in json.loads((tmp_path / "result.json").read_text())


def test_pack_result_needs_labels_and_dataset(tmp_path):
    out = run_pack(tmp_path, labels_dir=tmp_path)
    assert out.returncode != 0
    assert "The cohort check needs both labels_dir and dataset_dir." in out.stderr


def test_pack_result_cli_embeds_block_and_validates(tmp_path, cohort, hosted_dir):
    labels_dir, dataset_dir = cohort
    out = run_pack(tmp_path, labels_dir=labels_dir, dataset_dir=dataset_dir, cohort_stats_dir=hosted_dir)
    assert out.returncode == 0, out.stderr
    result = Result.from_json(tmp_path / "result.json")
    assert (
        result.cohort_stats["task"]["config_sha256"]
        == json.loads(hosted_stats_fp(hosted_dir, DATASET, VERSION, TASK).read_text())["task"][
            "config_sha256"
        ]
    )
    subprocess.run(["meds-dev-validate-result", f"result_fp={tmp_path / 'result.json'}"], check=True)

    filtered = build_cohort(tmp_path / "filtered", n_subjects=360)
    out = run_pack(tmp_path, labels_dir=filtered[0], dataset_dir=filtered[1], cohort_stats_dir=hosted_dir)
    assert out.returncode != 0
    assert "does not match the hosted cohort stats" in out.stderr


def test_result_with_full_block_fits_the_size_limit(tmp_path):
    """The largest block (every count reported, seven-digit counts) fits with the longest names in use."""
    cell = {"n_samples": 1234565, "n_subjects": 1234565, "n_positive": 1234565, "prevalence": 0.1234}
    block = {
        "dataset": {"dataset_version": "3.1:0.4.0-longer-version"},
        "task": {"config_sha256": "a" * 64},
        "counts": {
            **cell,
            "n_subjects_with_positive": 1234565,
            "subject_prevalence": 0.1234,
            "n_null_labels": 1234565,
        },
        "splits": {"by_split": {"held_out": cell}},
    }
    metric_names = (
        "binary_accuracy",
        "f1_score",
        "roc_auc_score",
        "average_precision_score",
        "calibration_error",
        "brier_score",
    )
    metrics = dict.fromkeys(metric_names, 0.123456789012345678)
    result = Result(
        dataset=max(DATASETS, key=len),
        task=max(TASKS, key=len),
        model=MODEL,
        timestamp=datetime.now(tz=UTC),
        result={"samples_equally_weighted": metrics, "subjects_equally_weighted": metrics},
        version="v",
        cohort_stats=block,
    )
    result.to_json(tmp_path / "result.json")
    assert (tmp_path / "result.json").stat().st_size / 1024 < MAX_SIZE_KB


def issue_body(block: dict, dataset: str = DATASET) -> str:
    result = {
        "dataset": dataset,
        "task": TASK,
        "model": MODEL,
        "timestamp": "2025-01-01T00:00:00",
        "result": {"auc": 0.5},
        "version": "v0.1.0",
        "cohort_stats": block,
    }
    return f"My result:\n\n```json\n{json.dumps(result, indent=2)}\n```\n"


def test_submission_with_matching_block_is_recorded(tmp_path, cohort, hosted_dir):
    block = cohort_block_for_result(DATASET, TASK, *cohort, cohort_stats_dir=hosted_dir)
    flags: list[str] = []
    n = process_submission(
        issue_body(block), output_dir=tmp_path / "7", cohort_stats_dir=hosted_dir, flags=flags
    )
    assert (n, flags) == (1, [])
    assert json.loads((tmp_path / "7" / "result.json").read_text())["cohort_stats"] == block


def test_submission_with_mismatching_block_is_rejected(tmp_path, cohort, hosted_dir):
    """The block of a filtered cohort (or of a stale task definition) rejects the submission; nothing is
    written."""
    filtered = build_cohort(tmp_path / "filtered", n_subjects=360)
    block = cohort_block_for_result(DATASET, TASK, *filtered, cohort_stats_dir=tmp_path / "none")
    with pytest.raises(ValueError, match="does not match the hosted cohort stats") as e:
        process_submission(issue_body(block), output_dir=tmp_path / "7", cohort_stats_dir=hosted_dir)
    assert "counts.n_subjects: expected 400, got 360" in str(e.value)
    assert "splits.by_split.held_out.n_subjects: expected 100, got 90" in str(e.value)

    block = cohort_block_for_result(DATASET, TASK, *cohort, cohort_stats_dir=hosted_dir)
    block["task"]["config_sha256"] = "0" * 64
    with pytest.raises(ValueError, match=r"task\.config_sha256"):
        process_submission(issue_body(block), output_dir=tmp_path / "7", cohort_stats_dir=hosted_dir)
    assert not (tmp_path / "7").exists()


def test_submission_without_hosted_file_is_flagged_not_rejected(tmp_path, cohort, hosted_dir):
    """Another dataset version has no hosted file: the result is recorded and the CLI prints a flag."""
    other = build_cohort(tmp_path / "other", version="10.0:synthetic")
    block = cohort_block_for_result(DATASET, TASK, *other, cohort_stats_dir=hosted_dir)
    body_fp = tmp_path / "body.md"
    body_fp.write_text(issue_body(block))
    out = subprocess.run(
        [
            "meds-dev-process-submission",
            "--issue_body_fp",
            str(body_fp),
            "--output_dir",
            str(tmp_path / "7"),
            "--cohort_stats_dir",
            str(hosted_dir),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "Wrote 1 validated result(s)." in out.stdout
    assert f"{COHORT_FLAG_PREFIX} ({DATASET}, {TASK}, {MODEL}): no cohort stats are hosted" in out.stdout
    assert (tmp_path / "7" / "result.json").is_file()


def test_submission_block_with_extra_content_is_rejected(tmp_path):
    block = {
        "dataset": {"dataset_version": VERSION},
        "task": {"config_sha256": "a" * 64},
        "counts": {"n_samples": 400},
        "labels_sha256": "b" * 64,
    }
    with pytest.raises(ValueError, match="unexpected keys"):
        process_submission(issue_body(block), output_dir=tmp_path / "7")


DEMO = "MIMIC-IV-demo"


def test_demo_names():
    """``<dataset>-demo`` names the results of a dataset's demo build, for each dataset that has one."""
    assert DEMO_DATASETS[DEMO] == "MIMIC-IV"
    assert DEMO_DATASETS["eICU-demo"] == "eICU"
    assert all(n not in DATASETS for n in DEMO_DATASETS)
    assert {DEMO_DATASETS[n] for n in DEMO_DATASETS} == {
        n for n, d in DATASETS.items() if "build_demo" in (d["commands"] or {})
    }


@pytest.mark.parametrize("dataset", [DEMO, "eICU-demo"])
def test_result_of_a_demo_build_validates(dataset):
    Result(dataset=dataset, task=TASK, model=MODEL, result={"auc": 0.5}, timestamp=datetime.now(tz=UTC))


@pytest.mark.parametrize("dataset", ["MIMIC-IV-full", "made-up-demo", "INSPECT-demo"])
def test_result_of_an_unknown_dataset_or_demo_is_rejected(dataset):
    """``INSPECT`` is registered but has no demo build."""
    with pytest.raises(ValueError, match="Unknown dataset"):
        Result(dataset=dataset, task=TASK, model=MODEL, result={"auc": 0.5}, timestamp=datetime.now(tz=UTC))


@pytest.fixture
def demo_hosted_dir(tmp_path: Path, cohort: tuple[Path, Path]) -> Path:
    """A cohort_stats directory that hosts the synthetic cohort under the demo's name only."""
    from meds_summary_stats.cohort import extract_cohort_stats, write_cohort_stats

    stats = extract_cohort_stats(*cohort, task_config=TASKS[TASK]["criteria_fp"], task_name=TASK)
    root = tmp_path / "demo_cohort_stats"
    write_cohort_stats(stats, hosted_stats_fp(root, DEMO, VERSION, TASK))
    return root


def test_demo_result_is_checked_against_the_demo_file(tmp_path, cohort, demo_hosted_dir):
    """A demo build records the full dataset's name and release in its dataset.json, so only the result's
    dataset name tells a demo cohort from a full one: the demo's file is found under the demo's name."""
    block = cohort_block_for_result(DEMO, TASK, *cohort, cohort_stats_dir=demo_hosted_dir)
    assert check_block(block, DEMO, TASK, demo_hosted_dir) is None

    filtered = build_cohort(tmp_path / "filtered", n_subjects=360)
    with pytest.raises(ValueError, match="does not match the hosted cohort stats"):
        cohort_block_for_result(DEMO, TASK, *filtered, cohort_stats_dir=demo_hosted_dir)

    flags: list[str] = []
    n = process_submission(
        issue_body(block, DEMO), output_dir=tmp_path / "7", cohort_stats_dir=demo_hosted_dir, flags=flags
    )
    assert (n, flags) == (1, [])


def test_full_dataset_result_is_not_checked_against_the_demo_file(tmp_path, cohort, demo_hosted_dir, caplog):
    """A full-dataset result of the same release is not compared with the demo's (much smaller) cohort; the
    warning and the flag point at the demo's name in case the result is the demo's."""
    with caplog.at_level("WARNING"):
        block = cohort_block_for_result(DATASET, TASK, *cohort, cohort_stats_dir=demo_hosted_dir)
    assert "the cohort was not checked" in caplog.text
    assert f"if the result is from the demo build, name its dataset {DEMO}" in caplog.text

    flag = check_block(block, DATASET, TASK, demo_hosted_dir)
    assert flag.startswith(f"no cohort stats are hosted for {DATASET} {VERSION} {TASK}")
    assert f"name its dataset {DEMO}" in flag


def test_pack_result_cli_with_a_demo_name(tmp_path, cohort, demo_hosted_dir):
    labels_dir, dataset_dir = cohort
    out = run_pack(
        tmp_path,
        dataset=DEMO,
        labels_dir=labels_dir,
        dataset_dir=dataset_dir,
        cohort_stats_dir=demo_hosted_dir,
    )
    assert out.returncode == 0, out.stderr
    assert Result.from_json(tmp_path / "result.json").dataset == DEMO
    subprocess.run(["meds-dev-validate-result", f"result_fp={tmp_path / 'result.json'}"], check=True)
