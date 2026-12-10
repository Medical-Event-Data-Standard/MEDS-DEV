import json
import random
import subprocess
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from MEDS_DEV import __version__ as MEDS_DEV_version
from MEDS_DEV.results import Result, _sanitize_nan_inf


def test_sanitize_nan_inf_preserves_tuples():
    result = _sanitize_nan_inf((1.0, float("nan"), (float("inf"), 2.0)))

    assert result == (1.0, None, (None, 2.0))
    assert isinstance(result, tuple)
    assert isinstance(result[2], tuple)


def test_validate_result_error():
    def run(result_fp: Path):
        cmd = ["meds-dev-validate-result", f"result_fp={result_fp}"]
        return subprocess.run(cmd, check=False, capture_output=True)

    with tempfile.TemporaryDirectory() as tempdir:
        non_existent_fp = Path(tempdir) / "non_existent.json"
        out = run(non_existent_fp)
        assert out.returncode != 0, "Validation should fail for non-existent file"
        assert f"FileNotFoundError: File not found: {non_existent_fp!s}" in out.stderr.decode()

    with tempfile.NamedTemporaryFile(suffix=".json") as temp:
        temp.write(b"")
        temp.flush()

        out = run(Path(temp.name))
        assert out.returncode != 0, "Validation should fail for empty file"
        assert "json.decoder.JSONDecodeError" in out.stderr.decode()

        # Let's make sure it passes for a valid file
        fake_result = Result(
            dataset="fake",
            task="fake",
            model="fake",
            version="fake",
            timestamp=datetime.now(tz=UTC),
            result={
                "per_patient": {"roc_auc_score": 0.5},
                "per_sample": {"roc_auc_score": 0.5},
            },
        )
        fake_result.to_json(temp.name, do_overwrite=True)
        out = run(Path(temp.name))
        assert out.returncode == 0, "Validation should pass for valid file"

        # Now we'll check that it fails if the file is too large, which may indicate that there is too much
        # data in the result.
        arr = [random.random() for _ in range(100000)]
        fake_result.result["per_patient"]["roc_auc_score"] = arr
        fake_result.to_json(temp.name, do_overwrite=True)
        file_size_kb = Path(temp.name).stat().st_size / 1024
        out = run(Path(temp.name))
        assert out.returncode != 0, "Validation should fail for large file"
        assert f"ValueError: Result file is too large ({file_size_kb:.2f} KB > 1.5 KB)" in out.stderr.decode()


def test_pack_result_error():
    with tempfile.TemporaryDirectory() as tempdir:
        non_existent_fp = Path(tempdir) / "non_existent.json"
        out = subprocess.run(
            ["meds-dev-pack-result", f"evaluation_fp={non_existent_fp}"],
            check=False,
            capture_output=True,
        )
        assert out.returncode != 0, "Packaging should fail for non-existent file"
        assert f"FileNotFoundError: File not found: {non_existent_fp!s}" in out.stderr.decode()


@pytest.mark.integration
def test_packages_result(packaged_result: Path):
    results_fp = packaged_result

    try:
        result = Result.from_json(results_fp)
    except Exception as e:
        raise AssertionError("Result should be packaged and decodable") from e

    assert result.version == MEDS_DEV_version

    ts = result.timestamp
    now = datetime.now(ts.tzinfo)
    assert ts < now and ts > now - timedelta(hours=2)

    try:
        subprocess.run(["meds-dev-validate-result", f"result_fp={results_fp}"], check=True)
    except subprocess.CalledProcessError as e:
        raise AssertionError("Result should be valid according to MEDS-DEV validator") from e


# --------------------------------------------------------------------------------------------------------
# Version 2 results
# --------------------------------------------------------------------------------------------------------

V2_TASK = "mortality/in_icu/first_24h"
V2_EVALUATION = {
    "samples_equally_weighted": {"binary_accuracy": 0.9, "f1_score": 0.3, "roc_auc_score": 0.8},
    "subjects_equally_weighted": {"binary_accuracy": 0.9, "roc_auc_score": 0.79},
    "bootstrap": {
        "n_resamples": 1000,
        "seed": 0,
        "level": 0.95,
        "method": "percentile",
        "ci": {
            "subject": {"roc_auc_score": [0.77, 0.83], "binary_accuracy": [0.88, 0.92]},
            "row": {"roc_auc_score": [0.78, 0.82]},
        },
        "n_failed": {"subject": 0, "row": 0},
        "draws": {
            "n": 200,
            "subject": {
                "roc_auc_score": [round(0.8 + 0.0001 * i, 4) for i in range(200)],
                "average_precision_score": [round(0.4 + 0.0001 * i, 4) for i in range(200)],
            },
        },
    },
    "coverage": {"n_subjects": 1850, "n_samples": 2150, "round_counts": 5},
}


def _cohort_stats(held_out: dict, task_digest: str | None = None) -> dict:
    from MEDS_DEV.models import task_criteria_path
    from MEDS_DEV.results.sections import sha256_file

    return {
        "stats_schema_version": "1",
        "aces_cohort_stats_version": "0.1.0",
        "dataset": {"dataset_name": "MIMIC-IV", "dataset_version": "3.1:0.4.0", "etl_name": "x"},
        "task": {"name": V2_TASK, "config_sha256": task_digest or sha256_file(task_criteria_path(V2_TASK))},
        "config": {
            "min_cell_size": 20,
            "min_cohort_size": 20,
            "min_outcome_cell_size": 10,
            "round_counts": 5,
        },
        "splits": {"by_split": {"held_out": held_out}},
    }


def _manifest(name: str, **reported) -> dict:
    m = {
        "contract_version": 4,
        "command": {"name": name, "config_digest": "sha256:" + "a" * 64},
        "code": {"repository": "/home/someone/algo", "git_commit": "c" * 40, "dirty": False},
        "resources": {
            "wall_seconds": 100.0,
            "memory": {"peak_process_tree_pss_bytes": 2**30, "peak_process_tree_rss_bytes": 2**31},
            "gpu": {"peak_allocated_bytes": None, "peak_reserved_bytes": None, "source": None},
            "hardware": {"cpu_model": "AMD EPYC 7763", "logical_cpus": 64, "hostname": "node042"},
        },
    }
    if reported:
        m["reported"] = reported
    return m


def _write_run(root: Path, manifests: list[dict]) -> Path:
    import yaml

    for m in manifests:
        d = root / m["command"]["name"]
        d.mkdir(parents=True)
        (d / "manifest.yaml").write_text(yaml.safe_dump(m))
    return root


def test_build_result_v2_without_optional_inputs(tmp_path: Path):
    from MEDS_DEV.results.__main__ import build_result

    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(V2_EVALUATION))
    result = build_result(dataset="MIMIC-IV", task=V2_TASK, model="random_predictor", evaluation_fp=eval_fp)

    assert result.schema_version == "2"
    assert result.result == V2_EVALUATION
    assert result.cohort is None and result.compute is None
    assert len(result.model_identity["definition_sha256"]) == 64


def test_build_result_withholds_threshold_metrics_when_outcome_suppressed(tmp_path: Path):
    from MEDS_DEV.results.__main__ import build_result

    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(V2_EVALUATION))
    stats_fp = tmp_path / "stats.json"

    stats_fp.write_text(
        json.dumps(_cohort_stats({"n_samples": 215, "n_subjects": 185, "outcome_suppressed": True}))
    )
    result = build_result(
        dataset="MIMIC-IV",
        task=V2_TASK,
        model="random_predictor",
        evaluation_fp=eval_fp,
        cohort_stats_fp=stats_fp,
    )
    assert "binary_accuracy" not in json.dumps(result.result)
    assert "f1_score" not in json.dumps(result.result)
    assert result.result["samples_equally_weighted"] == {"roc_auc_score": 0.8}
    assert result.cohort["withheld_metrics"] == ["binary_accuracy", "f1_score"]
    assert result.cohort["split"] == {
        "name": "held_out",
        "n_samples": 215,
        "n_subjects": 185,
        "outcome_suppressed": True,
    }

    stats_fp.write_text(
        json.dumps(
            _cohort_stats({"n_samples": 2150, "n_subjects": 1850, "n_positive": 160, "prevalence": 0.0744})
        )
    )
    result = build_result(
        dataset="MIMIC-IV",
        task=V2_TASK,
        model="random_predictor",
        evaluation_fp=eval_fp,
        cohort_stats_fp=stats_fp,
    )
    assert result.result == V2_EVALUATION
    assert "withheld_metrics" not in result.cohort


def test_build_result_rejects_stale_cohort_stats(tmp_path: Path):
    from MEDS_DEV.results.__main__ import build_result

    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(V2_EVALUATION))
    stats_fp = tmp_path / "stats.json"
    stats_fp.write_text(json.dumps(_cohort_stats({"n_samples": 215}, task_digest="0" * 64)))
    with pytest.raises(ValueError, match="another definition of task"):
        build_result(
            dataset="MIMIC-IV",
            task=V2_TASK,
            model="random_predictor",
            evaluation_fp=eval_fp,
            cohort_stats_fp=stats_fp,
        )


def test_build_result_reads_manifests_and_drops_identifying_fields(tmp_path: Path):
    from MEDS_DEV.results.__main__ import build_result

    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(V2_EVALUATION))
    top = {
        "config": {"min_subjects": 20, "top_k": 2},
        "features": [{"rank": 1, "code": "LAB//50912//mg/dL", "importance": 0.12}],
    }
    run = _write_run(
        tmp_path / "run",
        [
            _manifest(
                "train",
                training={"status": "early_stopped", "n_iterations": 40, "best_iteration": 32},
                compute={"flops": {"total": 1.5e12, "method": "estimate"}},
                top_features=top,
            ),
            _manifest("predict"),
        ],
    )

    result = build_result(
        dataset="MIMIC-IV",
        task=V2_TASK,
        model="random_predictor",
        evaluation_fp=eval_fp,
        model_output_dir=run,
    )
    as_text = json.dumps(result.as_dict())
    assert "node042" not in as_text and "/home/someone" not in as_text
    assert result.compute["hardware"] == {
        "cpu_model": "AMD EPYC 7763",
        "logical_cpus": 64,
        "source": "meds-algorithm",
    }
    assert result.compute["steps"]["train"]["flops"] == {"total": 1.5e12, "method": "estimate"}
    assert result.compute["steps"]["predict"]["peak_memory_bytes"] == 2**30
    assert result.training == {"train": {"status": "early_stopped", "n_iterations": 40, "best_iteration": 32}}
    assert set(result.model_identity["steps"]) == {"predict", "train"}
    assert result.extras is None, "top features are opt-in"
    assert "LAB//" not in as_text

    result = build_result(
        dataset="MIMIC-IV",
        task=V2_TASK,
        model="random_predictor",
        evaluation_fp=eval_fp,
        model_output_dir=run,
        extras=["top_features"],
    )
    assert result.extras["top_features"]["train"]["features"][0]["code"] == "LAB//50912//mg/dL"


def test_pack_and_validate_v2_cli(tmp_path: Path):
    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(V2_EVALUATION))
    stats_fp = tmp_path / "stats.json"
    stats_fp.write_text(
        json.dumps(_cohort_stats({"n_samples": 215, "n_subjects": 185, "outcome_suppressed": True}))
    )
    run = _write_run(
        tmp_path / "run", [_manifest("train", training={"status": "converged"}), _manifest("predict")]
    )
    result_fp = tmp_path / "result.json"

    subprocess.run(
        [
            "meds-dev-pack-result",
            "dataset=MIMIC-IV",
            f"task={V2_TASK}",
            "model=random_predictor",
            f"evaluation_fp={eval_fp}",
            f"result_fp={result_fp}",
            f"cohort_stats_fp={stats_fp}",
            f"model_output_dir={run}",
        ],
        check=True,
    )
    on_disk = json.loads(result_fp.read_text())
    assert on_disk["schema_version"] == "2"
    assert {"cohort", "compute", "training", "model_identity"} <= set(on_disk)
    assert result_fp.stat().st_size / 1024 < 16.0
    subprocess.run(["meds-dev-validate-result", f"result_fp={result_fp}"], check=True)


def test_build_result_withholds_draws_and_checks_coverage(tmp_path: Path):
    from MEDS_DEV.results.__main__ import build_result

    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(V2_EVALUATION))
    stats_fp = tmp_path / "stats.json"

    def build():
        return build_result(
            dataset="MIMIC-IV",
            task=V2_TASK,
            model="random_predictor",
            evaluation_fp=eval_fp,
            cohort_stats_fp=stats_fp,
        )

    disclosed = {"n_samples": 2150, "n_subjects": 1850, "n_positive": 160, "prevalence": 0.0744}
    stats_fp.write_text(json.dumps(_cohort_stats(disclosed)))
    result = build()
    assert result.result["bootstrap"]["draws"]["n"] == 200
    assert result.cohort["coverage_matches_split"] is True

    stats_fp.write_text(json.dumps(_cohort_stats({**disclosed, "n_subjects": 2000})))
    assert build().cohort["coverage_matches_split"] is False

    suppressed = {"n_samples": 2150, "n_subjects": 1850, "outcome_suppressed": True}
    stats_fp.write_text(json.dumps(_cohort_stats(suppressed)))
    assert build().result["bootstrap"]["draws"] == {"n": 0, "withheld": "outcome_floor"}


def test_draws_of_averaged_metrics_are_rejected(tmp_path: Path):
    from MEDS_DEV.results.__main__ import build_result

    evaluation = json.loads(json.dumps(V2_EVALUATION))
    evaluation["bootstrap"]["draws"]["subject"]["brier_score"] = [0.1] * 200
    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(evaluation))
    with pytest.raises(ValueError, match="may only be published"):
        build_result(dataset="MIMIC-IV", task=V2_TASK, model="random_predictor", evaluation_fp=eval_fp)
    with pytest.raises(ValueError, match="may only be published"):
        Result(
            dataset="d",
            task="t",
            model="m",
            timestamp=datetime.now(tz=UTC),
            result=evaluation,
            version="v",
            schema_version="2",
        )


def test_v2_submissions_are_size_checked_and_fit_an_issue(tmp_path: Path):
    from MEDS_DEV.web.process_submission import MAX_ISSUE_BODY_CHARS, validate_submission

    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(V2_EVALUATION))
    stats_fp = tmp_path / "stats.json"
    stats_fp.write_text(
        json.dumps(
            _cohort_stats({"n_samples": 2150, "n_subjects": 1850, "n_positive": 160, "prevalence": 0.0744})
        )
    )
    run = _write_run(
        tmp_path / "run", [_manifest("train", training={"status": "converged"}), _manifest("predict")]
    )
    result_fp = tmp_path / "result.json"
    subprocess.run(
        [
            "meds-dev-pack-result",
            "dataset=MIMIC-IV",
            f"task={V2_TASK}",
            "model=random_predictor",
            f"evaluation_fp={eval_fp}",
            f"result_fp={result_fp}",
            f"cohort_stats_fp={stats_fp}",
            f"model_output_dir={run}",
        ],
        check=True,
    )
    entry = json.loads(result_fp.read_text())
    assert entry["result"]["bootstrap"]["draws"]["n"] == 200

    # A batch of 10 compact v2 results with draws fits in one issue body. (Distinct model names need a
    # historical version, which skips the registry check.)
    batch = [dict(entry, model=f"m{i}", version="historical") for i in range(10)]
    body = "```json\n" + json.dumps(batch) + "\n```"
    assert len(body) < MAX_ISSUE_BODY_CHARS
    assert len(validate_submission(batch)) == 10

    # The size cap applies to submissions, not only to meds-dev-validate-result.
    too_large = dict(entry)
    too_large["result"] = dict(entry["result"], padding=list(range(5000)))
    with pytest.raises(ValueError, match="too large"):
        validate_submission(too_large)


def test_manifests_are_matched_to_the_result_steps(tmp_path: Path):
    """In a meds-dev-model output directory, only this task's and the shared steps are read."""
    from MEDS_DEV.results.__main__ import build_result

    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(V2_EVALUATION))
    root = tmp_path / "out"
    _write_run(root / "MIMIC-IV" / "_shared", [_manifest("pretrain")])
    _write_run(root / "MIMIC-IV" / V2_TASK, [_manifest("finetune"), _manifest("predict")])
    _write_run(root / "MIMIC-IV" / "other" / "task", [_manifest("other_step")])

    result = build_result(
        dataset="MIMIC-IV",
        task=V2_TASK,
        model="random_predictor",
        evaluation_fp=eval_fp,
        model_output_dir=root,
    )
    assert set(result.compute["steps"]) == {"pretrain", "finetune", "predict"}
    assert {r["source"] for r in result.compute["steps"].values()} == {"meds-algorithm"}


def test_build_result_for_a_run_of_another_commit(tmp_path: Path):
    """A pinned packager scoring a run made with another MEDS-DEV commit uses that run's task and model
    files."""
    from MEDS_DEV.results.__main__ import build_result
    from MEDS_DEV.results.sections import model_definition_sha256, sha256_file

    eval_fp = tmp_path / "results.json"
    eval_fp.write_text(json.dumps(V2_EVALUATION))
    other_task = tmp_path / "task.yaml"
    other_task.write_text("predicates: {}\n# edited in the run's commit\n")
    stats_fp = tmp_path / "stats.json"
    held_out = {"n_samples": 2150, "n_subjects": 1850, "n_positive": 160, "prevalence": 0.0744}
    stats_fp.write_text(json.dumps(_cohort_stats(held_out, task_digest=sha256_file(other_task))))
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    (model_dir / "model.yaml").write_text("steps: {}\n")
    (model_dir / "requirements.txt").write_text("foo==1.0\n")

    kwargs = {"dataset": "MIMIC-IV", "task": V2_TASK, "model": "random_predictor", "evaluation_fp": eval_fp}
    with pytest.raises(ValueError):  # the registered task YAML is not the one the statistics were made from
        build_result(**kwargs, cohort_stats_fp=stats_fp)

    result = build_result(
        **kwargs,
        cohort_stats_fp=stats_fp,
        task_config_fp=other_task,
        model_definition_dir=model_dir,
        version="meds-dev@" + "a" * 40,
    )
    assert result.cohort["task_config_sha256"] == sha256_file(other_task)
    assert result.model_identity["definition_sha256"] == model_definition_sha256(
        model_dir, model_dir / "requirements.txt"
    )
    assert result.version == "meds-dev@" + "a" * 40


def test_training_section_is_validated():
    from MEDS_DEV.results import Result

    entry = {
        "dataset": "MIMIC-IV",
        "task": V2_TASK,
        "model": "random_predictor",
        "timestamp": "2026-12-09T00:00:00+00:00",
        "version": "historical",
        "result": {"samples_equally_weighted": {"roc_auc_score": 0.8}},
        "schema_version": "2",
        "training": {"train": {"status": "converged", "n_iterations": 40}},
    }
    assert Result.from_dict(entry).training["train"]["status"] == "converged"
    with pytest.raises(ValueError, match="status must be one of"):
        Result.from_dict(dict(entry, training={"train": {"status": "max_iterations"}}))


def test_scheduler_job_compute_is_accepted():
    """A runner like smstl adds SLURM's per-job time and memory to a result: a valid version 2 result."""
    from MEDS_DEV.results import Result

    entry = {
        "dataset": "MIMIC-IV",
        "task": V2_TASK,
        "model": "random_predictor",
        "timestamp": "2026-12-09T00:00:00+00:00",
        "version": "meds-dev@" + "a" * 40,
        "result": {"samples_equally_weighted": {"roc_auc_score": 0.8}},
        "schema_version": "2",
        "compute": {
            "jobs": {
                "run": {"wall_seconds": 5400, "peak_memory_bytes": 31_700_000_000, "source": "scheduler"},
                "shared": {"wall_seconds": 86_000, "source": "scheduler"},
            }
        },
    }
    assert Result.from_dict(entry).compute["jobs"]["run"]["wall_seconds"] == 5400
    for bad in (
        {"jobs": {"pretrain": {"wall_seconds": 1, "source": "scheduler"}}},
        {"jobs": {"run": {"wall_seconds": 1}}},
        {"jobs": {"run": {"wall_seconds": -1, "source": "scheduler"}}},
        {"cost_usd": 3},
    ):
        with pytest.raises(ValueError):
            Result.from_dict({**entry, "compute": bad})
