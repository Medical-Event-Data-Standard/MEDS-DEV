"""Writes the solver status of a `meds_tab/lr` fit as a `manifest.yaml` (MEDS-DEV #485).

`meds-tab-model` (meds-tab >= 0.7.5) writes `training_info.json` next to a scikit-learn model: `n_iter`,
`max_iter` and `converged`. This script turns it into the `manifest.yaml` that the result packager reads; the
packager copies its `reported.training` (`status`, `n_iterations`) into the result's `training` section. lbfgs
converged if it stopped before `max_iter`. The file is JSON, which is also valid YAML. A warning goes to
stderr when the solver stopped at `max_iter`.

Usage: `python training_manifest.py <training_info.json> <manifest.yaml>`
"""

import json
import sys
from pathlib import Path


def write_training_manifest(training_info_fp: Path, manifest_fp: Path) -> dict:
    """Writes the manifest for a `training_info.json` and returns it.

    Examples:
        >>> import tempfile
        >>> with tempfile.TemporaryDirectory() as d:
        ...     info = Path(d) / "training_info.json"
        ...     _ = info.write_text(json.dumps({"n_iter": 412, "max_iter": 5000, "converged": True}))
        ...     manifest = write_training_manifest(info, Path(d) / "manifest.yaml")
        ...     on_disk = json.loads((Path(d) / "manifest.yaml").read_text())
        >>> manifest == on_disk, manifest["command"]["name"], manifest["reported"]["training"]
        (True, 'train_supervised', {'status': 'converged', 'n_iterations': 412})
        >>> with tempfile.TemporaryDirectory() as d:
        ...     info = Path(d) / "training_info.json"
        ...     _ = info.write_text(json.dumps({"n_iter": 5000, "max_iter": 5000, "converged": False}))
        ...     write_training_manifest(info, Path(d) / "manifest.yaml")["reported"]["training"]
        {'status': 'max_iter', 'n_iterations': 5000}
    """
    info = json.loads(Path(training_info_fp).read_text())
    status = "converged" if info["converged"] else "max_iter"
    manifest = {
        "command": {"name": "train_supervised"},
        "reported": {"training": {"status": status, "n_iterations": int(info["n_iter"])}},
    }
    Path(manifest_fp).parent.mkdir(parents=True, exist_ok=True)
    Path(manifest_fp).write_text(json.dumps(manifest))
    if status == "max_iter":
        print(
            f"WARNING: the logistic regression stopped at max_iter={info['max_iter']} without converging",
            file=sys.stderr,
        )
    return manifest


if __name__ == "__main__":
    write_training_manifest(Path(sys.argv[1]), Path(sys.argv[2]))
