"""Results may carry the time and peak memory of the jobs that ran the model (``compute``), e.g. from
smstl."""

import pytest

from MEDS_DEV.web.process_submission import validate_submission

ENTRY = {
    "dataset": "MIMIC-IV",
    "task": "mortality/in_icu/first_24h",
    "model": "meds_tab/tiny",
    "timestamp": "2026-11-24T10:00:00+00:00",
    "version": "meds-dev@" + "a" * 40,
    "result": {"samples_equally_weighted": {"roc_auc_score": 0.7}},
    "compute": {
        "jobs": {
            "run": {
                "wall_seconds": 5400,
                "peak_memory_bytes": 31_744_000_000,
                "cpu_seconds": 30_000,
                "cpus": 8,
                "gpus": 1,
                "gpu_type": "a100",
                "source": "scheduler",
            },
            "shared": {"wall_seconds": 86_000, "peak_memory_bytes": 120_000_000_000, "source": "scheduler"},
        }
    },
}


def test_submissions_with_compute_are_accepted():
    without = {k: v for k, v in ENTRY.items() if k != "compute"}
    results = validate_submission([ENTRY, {**without, "model": "random_predictor"}])
    assert results[0].compute["jobs"]["run"]["wall_seconds"] == 5400
    assert results[1].compute is None


@pytest.mark.parametrize(
    "compute",
    [
        {"jobs": {"run": {"wall_seconds": 1, "hostname": "node7", "source": "scheduler"}}},
        {"jobs": {"train": {"wall_seconds": 1, "source": "scheduler"}}},
        {"jobs": {"run": {"wall_seconds": "1h", "source": "scheduler"}}},
        {"jobs": {"run": {"gpu_type": "gpu-node-12/A100", "source": "scheduler"}}},
        {"total_seconds": 1},
    ],
)
def test_submissions_with_bad_compute_are_rejected(compute):
    with pytest.raises(ValueError):
        validate_submission({**ENTRY, "compute": compute})


def test_failed_unsupported_and_unconverged_runs_can_be_submitted():
    failed = {**ENTRY, "result": {}, "status": {"failed": True}}
    unsupported = {**ENTRY, "model": "random_predictor", "result": {}, "status": {"unsupported": True}}
    unconverged = {**ENTRY, "model": "meds_tab/lr", "status": {"converged": False}}
    results = validate_submission([failed, unsupported, unconverged])
    assert [r.status for r in results] == [{"failed": True}, {"unsupported": True}, {"converged": False}]


@pytest.mark.parametrize(
    "status",
    [{"failed": True}, {"unsupported": True}, {"failed": "true"}, {"error": "Traceback"}],
)
def test_bad_status_is_rejected(status):
    """Failed and unsupported results have no metrics; the block holds booleans only (no error text)."""
    with pytest.raises(ValueError):
        validate_submission({**ENTRY, "status": status})
