"""``meds-dev-task`` refuses a dataset built by an ETL version other than the pinned one, before ACES."""

import json
import subprocess

from MEDS_DEV import DATASETS, TASKS
from MEDS_DEV.datasets.version import pinned_etl


def _pinned_dataset_and_task() -> tuple[str, str, str]:
    for task, entry in sorted(TASKS.items()):
        for dataset in (entry["metadata"].supported_datasets if entry["metadata"] else None) or []:
            pin = pinned_etl(DATASETS[dataset]["requirements"])
            if pin:
                return dataset, task, pin[1]
    raise AssertionError("no task supports a dataset with a pinned ETL version")


def test_extract_task_fails_on_etl_version_mismatch(tmp_path) -> None:
    dataset, task, pinned = _pinned_dataset_and_task()
    dataset_dir = tmp_path / "dataset"
    (dataset_dir / "metadata").mkdir(parents=True)
    (dataset_dir / "data").mkdir()
    (dataset_dir / "metadata" / "dataset.json").write_text(json.dumps({"dataset_version": "1.0:999.0.0"}))

    out = subprocess.run(
        [
            "meds-dev-task",
            f"task={task}",
            f"dataset={dataset}",
            f"dataset_dir={dataset_dir}",
            f"output_dir={tmp_path / 'labels'}",
        ],
        capture_output=True,
        text=True,
    )

    assert out.returncode != 0
    assert "built by ETL version 999.0.0" in out.stderr
    assert f"=={pinned}" in out.stderr
    assert "allow_dataset_version_mismatch=true" in out.stderr
