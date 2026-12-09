"""The OMOP-from-Redivis build commands (EHRShot-OMOP, INSPECT-OMOP).

They use raw_input_dir when it holds the tables; otherwise they download them with MEDS-Extract's Redivis
source when REDIVIS_API_TOKEN is set; otherwise they stop with instructions. Run in bash with stub `meds-
extract-download` and `meds-extract-run`: no network, no data.
"""

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

DATASETS = Path(__file__).resolve().parents[1] / "src" / "MEDS_DEV" / "datasets"
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="needs bash")


def _stub(bin_dir: Path, name: str, body: str) -> None:
    path = bin_dir / name
    path.write_text("#!/bin/bash\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _run(
    tmp_path: Path, dataset: str, *, token: str | None, download_creates_person: bool, raw_has_person: bool
):
    command = yaml.safe_load((DATASETS / dataset / "dataset.yaml").read_text())["commands"]["build_full"]
    raw, temp, out, bin_dir = (tmp_path / n for n in ("raw", "temp", "out", "bin"))
    for d in (raw, temp, bin_dir):
        d.mkdir()
    if raw_has_person:
        (raw / "person").mkdir()
    # the download stub records its spec, then (optionally) leaves a person table where it was told to write
    _stub(
        bin_dir,
        "meds-extract-download",
        f'for a in "$@"; do case "$a" in spec=*) cp "${{a#spec=}}" "{tmp_path}/spec_seen.yaml";; '
        f'output_dir=*) O="${{a#output_dir=}}";; esac; done\n'
        + ('mkdir -p "$O/person"\n' if download_creates_person else "")
        + "exit 0\n",
    )
    _stub(bin_dir, "meds-extract-run", f'echo "$@" > "{tmp_path}/run_args"\nexit 0\n')
    script = "set -e\n" + command.format(output_dir=str(out), temp_dir=str(temp), raw_input_dir=str(raw))
    env = {k: v for k, v in os.environ.items() if k != "REDIVIS_API_TOKEN"}
    env["PATH"] = f"{bin_dir}:{env['PATH']}"
    if token is not None:
        env["REDIVIS_API_TOKEN"] = token
    proc = subprocess.run([BASH, "-c", script], capture_output=True, text=True, env=env)
    return proc, tmp_path


@pytest.mark.parametrize("dataset", ["EHRShot-OMOP", "INSPECT-OMOP"])
def test_uses_existing_tables_without_downloading(tmp_path, dataset):
    proc, t = _run(tmp_path, dataset, token="t0k", download_creates_person=True, raw_has_person=True)
    assert proc.returncode == 0, proc.stderr
    assert not (t / "spec_seen.yaml").exists()
    assert "spec=OMOP" in (t / "run_args").read_text() and "do_download=false" in (t / "run_args").read_text()


@pytest.mark.parametrize("dataset", ["EHRShot-OMOP", "INSPECT-OMOP"])
def test_stops_with_instructions_without_tables_or_token(tmp_path, dataset):
    proc, t = _run(tmp_path, dataset, token=None, download_creates_person=True, raw_has_person=False)
    assert proc.returncode == 1
    assert "REDIVIS_API_TOKEN" in proc.stderr and "raw_input_dir" in proc.stderr
    assert not (t / "spec_seen.yaml").exists() and not (t / "run_args").exists()


@pytest.mark.parametrize(
    ("dataset", "redivis", "version"),
    [("EHRShot-OMOP", "ehrshot:53gc", "v3.2"), ("INSPECT-OMOP", "inspect_ehr:dzc6", "v1.2")],
)
def test_downloads_with_a_token_then_converts(tmp_path, dataset, redivis, version):
    proc, t = _run(
        tmp_path, dataset, token="s3cret-token", download_creates_person=True, raw_has_person=False
    )
    assert proc.returncode == 0, proc.stderr
    spec_text = (t / "spec_seen.yaml").read_text()
    spec = yaml.safe_load(spec_text)["sources"]
    assert spec["dataset_version"] == version
    assert spec["dataset"] == [
        {"type": "redivis", "organization": "shahlab", "dataset": redivis, "version": version, "tables": "*"}
    ]
    assert "s3cret-token" not in spec_text + proc.stdout + proc.stderr  # read from the environment only
    assert f"dataset_version={version}" in (t / "run_args").read_text()


@pytest.mark.parametrize("dataset", ["EHRShot-OMOP", "INSPECT-OMOP"])
def test_fails_when_the_download_leaves_no_person_table(tmp_path, dataset):
    proc, t = _run(tmp_path, dataset, token="t0k", download_creates_person=False, raw_has_person=False)
    assert proc.returncode == 1
    assert "without a person table" in proc.stderr
    assert not (t / "run_args").exists()
