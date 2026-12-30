"""Submit packed results to MEDS-DEV, and the model that made them when MEDS-DEV does not have it yet.

``meds-dev-submit`` (:func:`main`) takes result files packed by ``meds-dev-pack-result`` and:

1. validates each one as the submission workflow will (:class:`MEDS_DEV.results.Result`, the size limit of
   ``meds-dev-validate-result``), and checks that its task supports its dataset;
2. for each model, looks it up in MEDS-DEV (on GitHub, branch ``dev``). A model that is not there needs a pull
   request first: an open one that adds it is reused; otherwise, given the model's folder (``--model-dir``, or
   the folder of a model registered only in the local checkout), the command forks MEDS-DEV, pushes a branch
   that adds the folder and opens the pull request. Results of such a model are submitted by running the
   command again once the pull request is merged: the workflow that records results rejects unknown models;
3. opens the result-submission issues that ``upload_benchmark_result.yaml`` records: the body has the
   headings of the ``benchmark-result.yml`` issue form and the results in a fenced ``json`` block, which
   :mod:`MEDS_DEV.web.process_submission` reads. By default the results of one model share an issue (a batch
   of at most ``MAX_BATCH_SIZE``); ``--one-issue-per-result`` opens one each. Each result is identified by a
   digest of its JSON, written in the issue, so a result that already has an issue is skipped (``--force``
   submits it again).

``--reason`` and ``--notes`` add a ``submission`` block to each result (see
:mod:`MEDS_DEV.results.submission`) and are repeated in the issue's description.

Nothing is opened without ``--yes``: by default the command prints what it would do. It drives GitHub
through the ``gh`` command line tool, logged in as the submitter. Without ``gh`` (or not logged in), it still
validates everything, then prints links instead: one GitHub issue form per result, filled in, and the steps
to open a model's pull request by hand (:func:`print_links`).
"""

import argparse
import contextlib
import dataclasses
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Any

from .. import __version__
from ..datasets import DATASETS, DEMO_DATASETS
from ..models import MODELS, load_model_yaml
from ..tasks import TASKS
from ..web.process_submission import MAX_BATCH_SIZE, extract_result_dict_from_issue_body, validate_submission
from . import Result
from .__main__ import MAX_SIZE_KB
from .submission import MAX_NOTES_CHARS, REASONS

UPSTREAM_REPO = "Medical-Event-Data-Standard/MEDS-DEV"
BASE_BRANCH = "dev"
RESULT_LABEL = "result-submission"
TITLE_PREFIX = "[Result Submission]"
MODELS_PATH = "src/MEDS_DEV/models"
# The files a model's folder needs; `requirements.txt` is optional, as in the registry.
MODEL_FILES = ("model.yaml", "README.md")
# MEDS-DEV holds a model's configuration, not its weights or data.
MAX_MODEL_FILE_BYTES = 1_000_000
# GitHub caps an issue body at 65,536 characters; the rest is headroom for the headings and description.
MAX_BODY_CHARS = 60_000

# The options of the issue form's "Submission reason" dropdown
# (`.github/ISSUE_TEMPLATE/benchmark-result.yml`).
REASON_LABELS = {
    "new": "New result",
    "reproduction": "Reproduction of an existing result",
    "hardware": "Rerun on different hardware or software",
    "correction": "Correction of an earlier result",
}
NO_RESPONSE = "_No response_"
# GitHub refuses longer URLs; a filled-in issue form link must stay under this.
MAX_URL_CHARS = 8_000


class SubmitError(Exception):
    """A submission that cannot go ahead; the message says why and what to do."""


def run(cmd: Sequence[str], check: bool = True, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Runs a command (``gh`` or ``git``) and returns its completed process; tests replace this function.

    Examples:
        >>> run([sys.executable, "-c", "print('hi')"]).stdout
        'hi\\n'
        >>> run([sys.executable, "-c", "import sys; sys.exit('no')"])
        Traceback (most recent call last):
            ...
        MEDS_DEV.results.submit.SubmitError: Command failed: ... -c ...: no
        >>> run([sys.executable, "-c", "import sys; sys.exit(3)"], check=False).returncode
        3
    """
    proc = subprocess.run(list(cmd), capture_output=True, text=True, cwd=cwd)
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise SubmitError(f"Command failed: {' '.join(cmd[:3])} ...: {detail}")
    return proc


@dataclasses.dataclass
class Entry:
    """One result to submit: its file, its validated result and the digest that identifies it."""

    path: Path
    result: Result
    digest: str

    @property
    def as_dict(self) -> dict[str, Any]:
        return self.result.to_dict()


def result_digest(as_dict: dict[str, Any]) -> str:
    """A short digest of a result's JSON, without its ``submission`` block, to find its earlier issues.

    Examples:
        >>> a = {"dataset": "d", "task": "t", "model": "m", "result": {"auroc": 0.7}}
        >>> result_digest(a)
        'meds-dev-...'
        >>> result_digest(a) == result_digest({**a, "submission": {"reason": "new"}})
        True
        >>> result_digest(a) == result_digest({**a, "result": {"auroc": 0.71}})
        False
    """
    core = {k: v for k, v in as_dict.items() if k != "submission"}
    text = json.dumps(core, sort_keys=True, separators=(",", ":"))
    return "meds-dev-" + hashlib.sha256(text.encode()).hexdigest()[:16]


def find_result_files(paths: Sequence[Path]) -> list[Path]:
    """The result files among ``paths``: each file, and each ``*.json`` holding a result under each folder.

    Examples:
        >>> with tempfile.TemporaryDirectory() as d:
        ...     d = Path(d)
        ...     (d / "a" / "b").mkdir(parents=True)
        ...     _ = (d / "a" / "b" / "result.json").write_text('{"dataset": "x", "model": "m", "result": {}}')
        ...     _ = (d / "a" / "results.json").write_text('{"auroc": 0.5}')
        ...     _ = (d / "a" / "notes.txt").write_text('')
        ...     [p.relative_to(d).as_posix() for p in find_result_files([d / "a"])]
        ['a/b/result.json']
        >>> find_result_files([Path("no/such/file.json")])
        Traceback (most recent call last):
            ...
        MEDS_DEV.results.submit.SubmitError: No such file or folder: no/such/file.json
    """
    files = []
    for path in paths:
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            for fp in sorted(path.rglob("*.json")):
                try:
                    content = json.loads(fp.read_text())
                except (OSError, ValueError):
                    continue
                if isinstance(content, dict) and {"dataset", "model", "result"} <= set(content):
                    files.append(fp)
        else:
            raise SubmitError(f"No such file or folder: {path.as_posix()}")
    return files


def _model_name(fp: Path) -> str | None:
    """The model a result file names, or ``None`` if it names none (its problems are reported later)."""
    try:
        content = json.loads(fp.read_text())
    except (OSError, ValueError):
        return None
    model = content.get("model") if isinstance(content, dict) else None
    return model if isinstance(model, str) else None


def check_model_dir(model_dir: Path, model: str) -> None:
    """Checks a model folder before it is proposed to MEDS-DEV; raises :class:`SubmitError` if it is not
    ready.

    Examples:
        >>> with tempfile.TemporaryDirectory() as d:
        ...     check_model_dir(Path(d), "my_model")
        Traceback (most recent call last):
            ...
        MEDS_DEV.results.submit.SubmitError: The folder of model my_model lacks model.yaml, README.md.
        >>> check_model_dir(Path("no/such/folder"), "my_model")
        Traceback (most recent call last):
            ...
        MEDS_DEV.results.submit.SubmitError: The folder of model my_model does not exist: no/such/folder
    """
    if not model_dir.is_dir():
        raise SubmitError(f"The folder of model {model} does not exist: {model_dir.as_posix()}")
    if missing := [f for f in MODEL_FILES if not (model_dir / f).is_file()]:
        raise SubmitError(f"The folder of model {model} lacks {', '.join(missing)}.")
    for fp in model_dir.rglob("*"):
        if fp.is_file() and fp.stat().st_size > MAX_MODEL_FILE_BYTES:
            raise SubmitError(
                f"{fp.as_posix()} is over {MAX_MODEL_FILE_BYTES // 1_000_000} MB: MEDS-DEV holds a model's "
                "configuration, not its weights or data. Publish those elsewhere (e.g. PyPI or the Hugging "
                "Face Hub) and download them from model.yaml."
            )
    try:
        load_model_yaml(model_dir / "model.yaml", model)
    except Exception as e:
        raise SubmitError(f"{e}") from e


@contextlib.contextmanager
def registered_model(model: str, model_dir: Path | None) -> Iterator[None]:
    """Registers a model that MEDS-DEV does not have yet, for as long as its results are checked.

    Results name their model, and :class:`Result` rejects a name that is not registered.

    Examples:
        >>> with registered_model("random_predictor", None):
        ...     "random_predictor" in MODELS
        True
        >>> with registered_model("not_a_model", None):
        ...     "not_a_model" in MODELS
        False
    """
    if model in MODELS or model_dir is None:
        yield
        return
    MODELS[model] = load_model_yaml(model_dir / "model.yaml", model)
    try:
        yield
    finally:
        MODELS.pop(model, None)


def check_names(result: Result) -> list[str]:
    """Problems with a result's dataset and task names that :class:`Result` leaves to the workflow.

    :class:`Result` checks the names only for results packed by this very version of MEDS-DEV; the dataset
    must also be one that the task supports.

    Examples:
        >>> import datetime
        >>> ts = datetime.datetime(2025, 1, 1, tzinfo=datetime.UTC)
        >>> ok = Result(dataset="MIMIC-IV", task="mortality/in_icu/first_24h", model="random_predictor",
        ...             timestamp=ts, result={}, version="old")
        >>> check_names(ok)
        []
        >>> check_names(dataclasses.replace(ok, task="not/a/task"))
        ['unknown task not/a/task']
        >>> check_names(dataclasses.replace(ok, dataset="NOPE"))
        ['unknown dataset NOPE', 'task mortality/in_icu/first_24h does not support dataset NOPE']
    """
    problems = []
    if result.dataset not in DATASETS and result.dataset not in DEMO_DATASETS:
        problems.append(f"unknown dataset {result.dataset}")
    if result.task not in TASKS:
        problems.append(f"unknown task {result.task}")
        return problems
    metadata = TASKS[result.task]["metadata"]
    supported = metadata.supported_datasets if metadata is not None else None
    dataset = DEMO_DATASETS.get(result.dataset, result.dataset)
    if supported is not None and dataset not in supported:
        problems.append(f"task {result.task} does not support dataset {result.dataset}")
    return problems


def load_entries(
    files: Sequence[Path], model_dirs: dict[str, Path], reason: str | None, notes: str | None
) -> tuple[list[Entry], list[str]]:
    """Reads and validates each result file; returns the entries and the problems found.

    ``reason`` and ``notes`` are written into each result's ``submission`` block.
    """
    entries, problems = [], []
    seen: dict[tuple[str, str, str], Path] = {}
    for fp in files:
        size_kb = fp.stat().st_size / 1024
        if size_kb > MAX_SIZE_KB:
            problems.append(f"{fp.as_posix()}: too large ({size_kb:.2f} KB > {MAX_SIZE_KB} KB)")
            continue
        try:
            as_dict = json.loads(fp.read_text())
        except ValueError as e:
            problems.append(f"{fp.as_posix()}: not JSON ({e})")
            continue
        if not isinstance(as_dict, dict):
            problems.append(f"{fp.as_posix()}: not one result (a JSON object)")
            continue
        if reason is not None or notes is not None:
            block = dict(as_dict.get("submission") or {})
            if reason is not None:
                block["reason"] = reason
            if notes is not None:
                block["notes"] = notes
            as_dict["submission"] = block
        model = as_dict.get("model")
        try:
            with registered_model(model, model_dirs.get(model) if isinstance(model, str) else None):
                result = Result.from_dict(as_dict)
        except Exception as e:
            hint = ""
            if "Unknown model" in str(e):
                hint = (
                    " (a model MEDS-DEV does not have yet: pass its folder as --model-dir; or a newer one: "
                    "upgrade MEDS-DEV)"
                )
            problems.append(f"{fp.as_posix()}: not a valid result: {e}{hint}")
            continue
        problems.extend(f"{fp.as_posix()}: {p}" for p in check_names(result))
        key = (result.dataset, result.task, result.model)
        if key in seen:
            problems.append(f"{fp.as_posix()}: a second result for {key}, after {seen[key].as_posix()}")
            continue
        seen[key] = fp
        entries.append(Entry(path=fp, result=result, digest=result_digest(result.to_dict())))
    return entries, problems


def issue_title(batch: Sequence[Entry]) -> str:
    """The title of an issue for one result, or for a batch of one model's results.

    Examples:
        >>> import datetime
        >>> ts = datetime.datetime(2025, 1, 1, tzinfo=datetime.UTC)
        >>> def entry(dataset, task):
        ...     r = Result(dataset=dataset, task=task, model="m", timestamp=ts, result={}, version="old")
        ...     return Entry(Path("r.json"), r, "x")
        >>> issue_title([entry("MIMIC-IV", "a/b")])
        '[Result Submission] m on MIMIC-IV: a/b'
        >>> issue_title([entry("MIMIC-IV", "a/b"), entry("eICU", "a/b"), entry("eICU", "c")])
        '[Result Submission] m: 3 results on MIMIC-IV, eICU'
    """
    first = batch[0].result
    if len(batch) == 1:
        return f"{TITLE_PREFIX} {first.model} on {first.dataset}: {first.task}"
    datasets = ", ".join(dict.fromkeys(e.result.dataset for e in batch))
    return f"{TITLE_PREFIX} {first.model}: {len(batch)} results on {datasets}"


def issue_body(batch: Sequence[Entry], reason: str | None, notes: str | None) -> str:
    """An issue body laid out as GitHub renders the ``benchmark-result.yml`` form.

    One result is written as a JSON object, a batch as a list; the digests of the results end the body.

    Examples:
        >>> import datetime
        >>> ts = datetime.datetime(2025, 1, 1, tzinfo=datetime.UTC)
        >>> r = Result(dataset="MIMIC-IV", task="a/b", model="m", timestamp=ts, result={"auroc": 0.7},
        ...            version="old")
        >>> print(issue_body([Entry(Path("r.json"), r, "meds-dev-0123")], "new", None))
        ### Dataset Name
        <BLANKLINE>
        MIMIC-IV
        <BLANKLINE>
        ### Task Name
        <BLANKLINE>
        a/b
        <BLANKLINE>
        ### Model Name
        <BLANKLINE>
        m
        <BLANKLINE>
        ### Submission reason
        <BLANKLINE>
        New result
        <BLANKLINE>
        ### Result JSON
        <BLANKLINE>
        ```json
        {
          "dataset": "MIMIC-IV",
          "task": "a/b",
          "model": "m",
          "timestamp": "2025-01-01T00:00:00+00:00",
          "result": {
            "auroc": 0.7
          },
          "version": "old"
        }
        ```
        <BLANKLINE>
        ### Description
        <BLANKLINE>
        _No response_
        <BLANKLINE>
        Submitted with `meds-dev-submit` (MEDS-DEV ...). Result digests: `meds-dev-0123`.
    """
    results = [e.as_dict for e in batch]
    payload = results[0] if len(results) == 1 else results
    sections = {
        "Dataset Name": ", ".join(dict.fromkeys(e.result.dataset for e in batch)),
        "Task Name": ", ".join(dict.fromkeys(e.result.task for e in batch)),
        "Model Name": batch[0].result.model,
        "Submission reason": REASON_LABELS[reason] if reason else NO_RESPONSE,
        "Result JSON": f"```json\n{json.dumps(payload, indent=2, allow_nan=False)}\n```",
        "Description": notes or NO_RESPONSE,
    }
    body = "\n\n".join(f"### {heading}\n\n{text}" for heading, text in sections.items())
    digests = ", ".join(f"`{e.digest}`" for e in batch)
    return f"{body}\n\nSubmitted with `meds-dev-submit` (MEDS-DEV {__version__}). Result digests: {digests}."


def check_body(body: str) -> None:
    """Reads an issue body back as the submission workflow will (:mod:`MEDS_DEV.web.process_submission`)."""
    validate_submission(extract_result_dict_from_issue_body(body))


def batch_entries(entries: Sequence[Entry], one_per_result: bool) -> list[list[Entry]]:
    """Splits one model's entries into issues: one each, or batches that fit an issue.

    Examples:
        >>> import datetime
        >>> ts = datetime.datetime(2025, 1, 1, tzinfo=datetime.UTC)
        >>> es = [Entry(Path("r.json"), Result(dataset="d", task=f"t{i}", model="m", timestamp=ts, result={},
        ...                                    version="old"), "x") for i in range(250)]
        >>> [len(b) for b in batch_entries(es, one_per_result=False)]
        [100, 100, 50]
        >>> len(batch_entries(es[:3], one_per_result=True))
        3
    """
    if one_per_result:
        return [[e] for e in entries]
    batches: list[list[Entry]] = [[]]
    size = 0
    for e in entries:
        n = len(json.dumps(e.as_dict, indent=2)) + 200
        if batches[-1] and (len(batches[-1]) >= MAX_BATCH_SIZE or size + n > MAX_BODY_CHARS):
            batches.append([])
            size = 0
        batches[-1].append(e)
        size += n
    return batches


class GitHub:
    """What ``meds-dev-submit`` asks of GitHub, through the ``gh`` command line tool."""

    def __init__(self, repo: str = UPSTREAM_REPO, base: str = BASE_BRANCH):
        self.repo = repo
        self.base = base

    def unavailable(self) -> str | None:
        """Why ``gh`` cannot be used (not installed, not logged in), or ``None`` if it can."""
        if shutil.which("gh") is None:
            return "the GitHub command line tool `gh` is not installed (https://cli.github.com)"
        if run(["gh", "auth", "status"], check=False).returncode != 0:
            return "`gh` is not logged in to GitHub (run `gh auth login`)"
        return None

    def ensure_ready(self) -> None:
        """Raises :class:`SubmitError` unless ``gh`` is installed and logged in."""
        problem = self.unavailable()
        if problem:
            raise SubmitError(f"meds-dev-submit cannot reach GitHub: {problem}.")

    def public_has_model(self, model: str) -> bool | None:
        """Whether the base branch has the model, read without ``gh`` from the public repository; ``None``
        when GitHub cannot be reached."""
        url = f"https://raw.githubusercontent.com/{self.repo}/{self.base}/{MODELS_PATH}/{model}/model.yaml"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=10):
                return True
        except urllib.error.HTTPError as e:
            return False if e.code == 404 else None
        except (urllib.error.URLError, TimeoutError, OSError):
            return None

    def has_model(self, model: str) -> bool:
        """Whether the base branch of the repository has the model."""
        path = f"repos/{self.repo}/contents/{MODELS_PATH}/{model}/model.yaml?ref={self.base}"
        proc = run(["gh", "api", path, "--silent"], check=False)
        if proc.returncode == 0:
            return True
        if "404" in proc.stderr or "Not Found" in proc.stderr:
            return False
        raise SubmitError(f"Could not look model {model} up on GitHub: {proc.stderr.strip()}")

    def find_model_pr(self, model: str) -> str | None:
        """The URL of an open pull request that adds files under the model's folder, if there is one."""
        proc = run(
            ["gh", "pr", "list", "-R", self.repo, "--state", "open", "--limit", "200", "--json", "url,files"]
        )
        prefix = f"{MODELS_PATH}/{model}/"
        for pr in json.loads(proc.stdout or "[]"):
            if any(f.get("path", "").startswith(prefix) for f in pr.get("files") or []):
                return pr["url"]
        return None

    def find_issue(self, digest: str) -> str | None:
        """The URL of an issue, open or closed, that names a result digest, if there is one."""
        proc = run(
            [
                "gh", "issue", "list", "-R", self.repo, "--state", "all", "--limit", "5",
                "--search", f'"{digest}" in:body', "--json", "url",
            ]
        )  # fmt: skip
        found = json.loads(proc.stdout or "[]")
        return found[0]["url"] if found else None

    def login(self) -> str:
        return run(["gh", "api", "user", "--jq", ".login"]).stdout.strip()

    def open_model_pr(self, model: str, model_dir: Path, title: str, body: str) -> str:
        """Forks the repository, pushes a branch that adds the model's folder, and opens a pull request."""
        login = self.login()
        name = self.repo.split("/", 1)[1]
        branch = f"add-model/{model}"
        run(["gh", "repo", "fork", self.repo, "--clone=false"])
        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp) / name
            run(["git", "clone", "--depth", "1", "--branch", self.base, f"https://github.com/{self.repo}.git",
                 str(clone)])  # fmt: skip
            run(["git", "-C", str(clone), "checkout", "-b", branch])
            dest = clone / MODELS_PATH / model
            if dest.exists():
                raise SubmitError(f"{self.repo}@{self.base} already has {MODELS_PATH}/{model}.")
            shutil.copytree(
                model_dir,
                dest,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".venv", ".git", "*.egg-info"),
            )
            run(["git", "-C", str(clone), "add", "--", f"{MODELS_PATH}/{model}"])
            run(["git", "-C", str(clone), "commit", "-m", f"Add model {model}"])
            # The credentials of `gh`, for this push only (as `gh auth setup-git` would, without changing the
            # user's git configuration).
            run(
                [
                    "git", "-C", str(clone), "-c", "credential.helper=",
                    "-c", "credential.helper=!gh auth git-credential",
                    "push", f"https://github.com/{login}/{name}.git", f"HEAD:refs/heads/{branch}",
                ]
            )  # fmt: skip
            body_fp = Path(tmp) / "body.md"
            body_fp.write_text(body, encoding="utf-8")
            proc = run(
                [
                    "gh", "pr", "create", "-R", self.repo, "--base", self.base, "--head", f"{login}:{branch}",
                    "--title", title, "--body-file", str(body_fp),
                ]
            )  # fmt: skip
        return proc.stdout.strip().splitlines()[-1]

    def open_issue(self, title: str, body: str) -> tuple[str, bool]:
        """Opens a result-submission issue; returns its URL and whether it has the label.

        GitHub drops the labels of an issue opened through its API by someone who cannot triage the
        repository, and the workflow that records results starts only once the label is on the issue.
        """
        with tempfile.TemporaryDirectory() as tmp:
            body_fp = Path(tmp) / "body.md"
            body_fp.write_text(body, encoding="utf-8")
            cmd = ["gh", "issue", "create", "-R", self.repo, "--title", title, "--body-file", str(body_fp)]
            proc = run([*cmd, "--label", RESULT_LABEL], check=False)
            if proc.returncode != 0:
                proc = run(cmd)
        url = proc.stdout.strip().splitlines()[-1]
        labels = json.loads(run(["gh", "issue", "view", url, "--json", "labels"]).stdout or "{}")
        labelled = any(label.get("name") == RESULT_LABEL for label in labels.get("labels", []))
        if not labelled:
            run(
                [
                    "gh", "issue", "comment", url, "--body",
                    f"Submitted with `meds-dev-submit`. GitHub did not let me add the `{RESULT_LABEL}` "
                    "label; could a maintainer add it so the workflow records these results? Thank you!",
                ]
            )  # fmt: skip
        return url, labelled


def model_pr_body(model: str, entries: Sequence[Entry]) -> str:
    """The description of a pull request that adds a model, listing the results that wait for it.

    Examples:
        >>> print(model_pr_body("my_model", []))
        Adds the model `my_model` to MEDS-DEV (opened by `meds-dev-submit`).
        ...
    """
    lines = [
        f"Adds the model `{model}` to MEDS-DEV (opened by `meds-dev-submit`).",
        "",
        "## Checklist",
        "",
        "- [ ] `README.md` describes the model, its training, and how to cite it",
        "- [ ] `model.yaml` has `metadata` (with `contacts`), a `profile` and its `steps`",
        "- [ ] `requirements.txt` pins the model's package to a released version",
        "- [ ] The model runs on a demo dataset (`scripts/smoke_test.py`, or the `integration` label)",
        "- [ ] The code, and any weights it downloads, are public, so others can reproduce its results",
    ]
    if entries:
        lines += ["", f"## Results waiting for this model ({len(entries)})", ""]
        lines += [f"- {e.result.dataset} · {e.result.task}" for e in entries[:50]]
        if len(entries) > 50:
            lines.append(f"- ... and {len(entries) - 50} more")
        lines += ["", "They will be submitted with `meds-dev-submit` once this pull request is merged."]
    return "\n".join(lines)


def submit(
    paths: Sequence[Path],
    model_dir: Path | None = None,
    reason: str | None = None,
    notes: str | None = None,
    one_per_result: bool = False,
    force: bool = False,
    yes: bool = False,
    github: GitHub | None = None,
    out: Callable[[str], None] = print,
    model: str | None = None,
) -> int:
    """Validates the results under ``paths`` and submits them (see the module docstring); returns an exit
    code.

    With no ``paths``, only the pull request that adds the model in ``model_dir`` is opened (named ``model``,
    else after the folder), so a model can be proposed before it has results. Without ``yes``, nothing is
    opened: the plan is printed.
    """
    github = github or GitHub()
    if notes is not None and len(notes) > MAX_NOTES_CHARS:
        raise SubmitError(f"--notes holds {len(notes)} characters; at most {MAX_NOTES_CHARS}.")
    if not paths:
        problem = github.unavailable()
        if problem:
            name = model or (model_name_of(model_dir) if model_dir else None)
            if model_dir is None or name is None:
                raise SubmitError("Give result files to submit, or --model-dir to propose a model.")
            check_model_dir(model_dir, name)
            out(f"Not using GitHub directly: {problem}. Open it yourself:\n")
            print_model_pr_steps(name, model_dir, [], github, out)
            return 0
        return _submit_model_only(model_dir, model, yes, github, out)

    files = find_result_files(paths)
    if not files:
        raise SubmitError("No result files found; pack results with `meds-dev-pack-result` first.")

    # Which models MEDS-DEV does not have yet, and their folders.
    names = {n for n in map(_model_name, files) if n is not None}
    model_dirs: dict[str, Path] = {}
    if model_dir is not None:
        unknown = sorted(n for n in names if n not in MODELS)
        if len(unknown) != 1 and len(names) != 1:
            raise SubmitError(
                "--model-dir needs the results of one model (or of one model MEDS-DEV does not have); "
                f"these name {sorted(names)}."
            )
        target = unknown[0] if len(unknown) == 1 else next(iter(names))
        check_model_dir(model_dir, target)
        model_dirs[target] = model_dir

    entries, problems = load_entries(files, model_dirs, reason, notes)
    if problems:
        out(f"{len(problems)} problem(s); nothing was submitted:")
        for p in problems:
            out(f"  - {p}")
        return 1
    out(f"{len(entries)} result(s) are valid.")
    for e in entries:
        if e.result.dataset in DEMO_DATASETS:
            out(f"  note: {e.path.as_posix()} is a result on demo data ({e.result.dataset}).")

    problem = github.unavailable()
    if problem:
        out(f"\nNot using GitHub directly: {problem}. Open these yourself:\n")
        print_links(entries, model_dirs, reason, notes, github, out)
        return 0

    by_model: dict[str, list[Entry]] = {}
    for e in entries:
        by_model.setdefault(e.result.model, []).append(e)

    model_prs: list[tuple[str, Path, list[Entry]]] = []  # pull requests to open
    waiting: list[tuple[str, str | None, list[Entry]]] = []  # results that wait for a model's pull request
    issues: list[list[Entry]] = []
    for model, model_entries in by_model.items():
        if github.has_model(model):
            todo = []
            for e in model_entries:
                earlier = None if force else github.find_issue(e.digest)
                if earlier:
                    what = f"{e.result.dataset} · {e.result.task} · {model}"
                    out(f"  skip: {what} was already submitted: {earlier}")
                else:
                    todo.append(e)
            issues += batch_entries(todo, one_per_result) if todo else []
            continue
        pr = github.find_model_pr(model)
        if pr:
            waiting.append((model, pr, model_entries))
            continue
        folder = model_dirs.get(model)
        if folder is None and model in MODELS:
            folder = Path(MODELS[model]["model_dir"])
            check_model_dir(folder, model)
        if folder is None:
            raise SubmitError(
                f"Model {model} is not in MEDS-DEV and has no open pull request. Pass its folder (with "
                "model.yaml, README.md, requirements.txt) as --model-dir to open one; see https://github.com/"
                "McDermottHealthAI/meds-algorithm to make one."
            )
        model_prs.append((model, folder, model_entries))
        waiting.append((model, None, model_entries))

    for batch in issues:
        check_body(issue_body(batch, reason, notes))

    # The plan.
    out("")
    for model, folder, _ in model_prs:
        target = f"{github.repo}@{github.base}"
        out(f"Open a pull request that adds model {model} from {folder.as_posix()} to {target}.")
    for model, pr, model_entries in waiting:
        if pr:
            out(f"Model {model} is not merged yet; its pull request: {pr}.")
        n = len(model_entries)
        out(f"  {n} result(s) of {model} wait for it: run this command again once it is merged.")
    for batch in issues:
        out(f"Open issue: {issue_title(batch)} ({len(batch)} result(s))")
    if not model_prs and not issues:
        out("Nothing to open.")
        return 0
    if not yes:
        out("\nDry run: nothing was opened. Run again with --yes to open these.")
        return 0

    out("")
    for model, folder, model_entries in model_prs:
        url = github.open_model_pr(model, folder, f"Add model {model}", model_pr_body(model, model_entries))
        out(f"Opened the pull request for model {model}: {url}")
    unlabelled = []
    for batch in issues:
        url, labelled = github.open_issue(issue_title(batch), issue_body(batch, reason, notes))
        out(f"Opened {url}")
        if not labelled:
            unlabelled.append(url)
    if unlabelled:
        out(
            f"\nGitHub did not let you label {len(unlabelled)} issue(s) `{RESULT_LABEL}`; a comment on each "
            "asks a maintainer to add it. The results are recorded once the label is on."
        )
    return 0


def model_name_of(model_dir: Path) -> str:
    """A model's MEDS-DEV name from its folder: the path under ``src/MEDS_DEV/models`` (so the approaches of
    one model, in subfolders, keep their full name), else the folder's own name.

    Examples:
        >>> model_name_of(Path("MEDS-DEV/src/MEDS_DEV/models/my_model/finetune"))
        'my_model/finetune'
        >>> model_name_of(Path("src/MEDS_DEV/models/retain/"))
        'retain'
        >>> model_name_of(Path("/home/me/my_model"))
        'my_model'
    """
    parts = model_dir.resolve().parts
    anchor = tuple(Path(MODELS_PATH).parts)
    for i in range(len(parts) - len(anchor), -1, -1):
        if tuple(parts[i : i + len(anchor)]) == anchor and i + len(anchor) < len(parts):
            return "/".join(parts[i + len(anchor) :])
    return model_dir.name


def prefilled_issue_url(repo: str, entry: Entry, reason: str | None, notes: str | None) -> str | None:
    """A link to the ``benchmark-result.yml`` form with one result filled in (GitHub fills a form's fields
    from query parameters named by their ids), or ``None`` if it would be too long for a URL.

    Examples:
        >>> import datetime
        >>> ts = datetime.datetime(2025, 1, 1, tzinfo=datetime.UTC)
        >>> r = Result(dataset="MIMIC-IV", task="a/b", model="m", timestamp=ts, result={}, version="old")
        >>> url = prefilled_issue_url("o/r", Entry(Path("r.json"), r, "meds-dev-0123"), "new", "1x A100")
        >>> q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        >>> q["template"], q["labels"], q["reason"]
        (['benchmark-result.yml'], ['result-submission'], ['New result'])
        >>> q["title"]
        ['[Result Submission] m on MIMIC-IV: a/b']
        >>> json.loads(q["result"][0])["task"]
        'a/b'
        >>> print(q["description"][0])
        1x A100
        <BLANKLINE>
        Submitted with `meds-dev-submit` (MEDS-DEV ...). Result digests: `meds-dev-0123`.
        >>> big = Result(dataset="MIMIC-IV", task="a/b", model="m", timestamp=ts, version="old",
        ...              result={f"k{i}": 0.5 for i in range(2000)})
        >>> prefilled_issue_url("o/r", Entry(Path("r.json"), big, "x"), None, None) is None
        True
    """
    r = entry.result
    footer = f"Submitted with `meds-dev-submit` (MEDS-DEV {__version__}). Result digests: `{entry.digest}`."
    fields = {
        "template": "benchmark-result.yml",
        "title": issue_title([entry]),
        "labels": RESULT_LABEL,
        "dataset": r.dataset,
        "task": r.task,
        "model": r.model,
        **({"reason": REASON_LABELS[reason]} if reason else {}),
        "description": f"{notes}\n\n{footer}" if notes else footer,
    }
    for indent in (2, None):
        fields["result"] = json.dumps(entry.as_dict, indent=indent, allow_nan=False)
        url = f"https://github.com/{repo}/issues/new?{urllib.parse.urlencode(fields)}"
        if len(url) <= MAX_URL_CHARS:
            return url
    return None


def print_model_pr_steps(
    model: str, folder: Path | None, entries: Sequence[Entry], github: GitHub, out: Callable[[str], None]
) -> None:
    """How to open the pull request that adds a model, by hand."""
    branch = f"add-model/{model}"
    title = urllib.parse.quote(f"Add model {model}")
    body = urllib.parse.quote(
        model_pr_body(model, entries).replace("opened by `meds-dev-submit`", "via `meds-dev-submit`")
    )
    source = folder.as_posix() if folder else f"<the folder of {model}, with model.yaml and README.md>"
    out(f"Model {model} is not in MEDS-DEV yet: open its pull request against `{github.base}` first.")
    out(f"  1. Fork https://github.com/{github.repo}/fork, then in a clone of your fork:")
    out(f"       git checkout -b {branch} origin/{github.base}")
    if "/" in model:
        out(f"       mkdir -p {MODELS_PATH}/{model.rsplit('/', 1)[0]}")
    out(f"       cp -r {source} {MODELS_PATH}/{model}")
    out(
        f"       git add {MODELS_PATH}/{model} && "
        f'git commit -m "Add model {model}" && git push -u origin {branch}'
    )
    out("  2. Open the pull request (replace YOUR_GITHUB_USER):")
    out(
        f"       https://github.com/{github.repo}/compare/{github.base}...YOUR_GITHUB_USER:{branch}"
        f"?expand=1&title={title}&body={body}"
    )
    if entries:
        out(f"  {len(entries)} result(s) of {model} wait for it: run this command again once it is merged.")


def print_links(
    entries: Sequence[Entry],
    model_dirs: dict[str, Path],
    reason: str | None,
    notes: str | None,
    github: GitHub,
    out: Callable[[str], None],
) -> None:
    """Without ``gh``: a filled-in issue form link per result of a model MEDS-DEV has, and the steps to open
    the pull request of a model it does not have yet.

    Earlier submissions cannot be looked up this way.
    """
    by_model: dict[str, list[Entry]] = {}
    for e in entries:
        by_model.setdefault(e.result.model, []).append(e)
    for model, model_entries in by_model.items():
        known = github.public_has_model(model)
        if known is False:
            folder = model_dirs.get(model)
            if folder is None and model in MODELS:
                folder = Path(MODELS[model]["model_dir"])
            print_model_pr_steps(model, folder, model_entries, github, out)
            out("")
            continue
        if known is None:
            out(f"Could not check whether MEDS-DEV has model {model}: the issues below need it merged.")
        out(f"Results of {model}: open each link, check the form, and submit it.")
        for e in model_entries:
            url = prefilled_issue_url(github.repo, e, reason, notes)
            what = f"{e.result.dataset} · {e.result.task}"
            if url:
                out(f"  {what}:\n    {url}")
            else:
                out(
                    f"  {what}: too long for a link; open https://github.com/{github.repo}/issues/new?"
                    f"template=benchmark-result.yml and paste {e.path.as_posix()} into it."
                )
        out("")
    out(
        "Before opening them, check that these results are not already submitted: "
        f"https://github.com/{github.repo}/issues?q=label%3A{RESULT_LABEL}"
    )


def _submit_model_only(
    model_dir: Path | None, model: str | None, yes: bool, github: GitHub, out: Callable[[str], None]
) -> int:
    """Opens the pull request that adds the model in ``model_dir``, with no results yet."""
    if model_dir is None:
        raise SubmitError("Give result files to submit, or --model-dir to open the pull request of a model.")
    name = model or model_name_of(model_dir)
    check_model_dir(model_dir, name)
    github.ensure_ready()
    if github.has_model(name):
        raise SubmitError(
            f"{github.repo}@{github.base} already has model {name}; pass --model to name a new one."
        )
    pr = github.find_model_pr(name)
    if pr:
        out(f"Model {name} already has an open pull request: {pr}.")
        return 0
    out(
        f"Open a pull request that adds model {name} from {model_dir.as_posix()} "
        f"to {github.repo}@{github.base}."
    )
    if not yes:
        out("\nDry run: nothing was opened. Run again with --yes to open it.")
        return 0
    url = github.open_model_pr(name, model_dir, f"Add model {name}", model_pr_body(name, []))
    out(f"Opened the pull request for model {name}: {url}")
    return 0


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="meds-dev-submit",
        description=(
            "Submit results packed by meds-dev-pack-result to MEDS-DEV: validate them, open the pull request "
            "that adds their model if MEDS-DEV does not have it yet, and open the result-submission issues. "
            "Prints what it would do unless --yes is given."
        ),
    )
    parser.add_argument(
        "results",
        nargs="*",
        type=Path,
        help="Result files, or folders to search for them. None, with --model-dir: only open the model's PR.",
    )
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=None,
        help="The folder of a model MEDS-DEV does not have yet (model.yaml, README.md, requirements.txt).",
        metavar="DIR",
    )
    parser.add_argument(
        "--reason", choices=REASONS, default=None, help="Why these results are submitted (written in them)."
    )
    parser.add_argument(
        "--notes",
        default=None,
        help=f"Public notes on the results, e.g. the hardware they ran on (at most {MAX_NOTES_CHARS} chars).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help=(
            "The model's MEDS-DEV name when opening its PR without results (default: its path under "
            "src/MEDS_DEV/models, e.g. my_model/finetune, else the folder's name)."
        ),
    )
    parser.add_argument("--one-issue-per-result", action="store_true", help="Open one issue per result.")
    parser.add_argument("--force", action="store_true", help="Submit results that were already submitted.")
    parser.add_argument(
        "--yes", action="store_true", help="Open the pull request and issues (not a dry run)."
    )
    parser.add_argument("--repo", default=UPSTREAM_REPO, help=argparse.SUPPRESS)
    parser.add_argument("--base", default=BASE_BRANCH, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        code = submit(
            args.results,
            model_dir=args.model_dir,
            reason=args.reason,
            notes=args.notes,
            one_per_result=args.one_issue_per_result,
            force=args.force,
            yes=args.yes,
            github=GitHub(args.repo, args.base),
            model=args.model,
        )
    except SubmitError as e:
        sys.exit(f"meds-dev-submit: {e}")
    sys.exit(code)


if __name__ == "__main__":  # pragma: no cover
    main()
