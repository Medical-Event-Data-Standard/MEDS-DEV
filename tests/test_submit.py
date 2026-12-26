"""``meds-dev-submit``: validating packed results and opening the pull request and issues that submit them.

GitHub is never called: :class:`FakeGitHub` stands in for :class:`MEDS_DEV.results.submit.GitHub` in the tests
of :func:`submit`, and the tests of ``GitHub`` itself replace :func:`MEDS_DEV.results.submit.run`.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from MEDS_DEV import MODELS, TASKS
from MEDS_DEV.results import submit as submit_module
from MEDS_DEV.results.submit import RESULT_LABEL, GitHub, SubmitError, main, submit
from MEDS_DEV.web.process_submission import extract_result_dict_from_issue_body, validate_submission

MIMIC_TASKS = sorted(
    name
    for name, task in TASKS.items()
    if task["metadata"] is not None and "MIMIC-IV" in (task["metadata"].supported_datasets or [])
)[:3]


def write_result(path: Path, task: str, model: str = "random_predictor", dataset: str = "MIMIC-IV", **extra):
    path.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "dataset": dataset,
        "task": task,
        "model": model,
        "timestamp": "2026-01-01T00:00:00+00:00",
        "version": "meds-dev@" + "a" * 40,
        "result": {"samples_equally_weighted": {"roc_auc_score": 0.7}},
        **extra,
    }
    path.write_text(json.dumps(result))
    return path


class FakeGitHub(GitHub):
    """Records what would be opened on a GitHub with these models, model pull requests and issues."""

    def __init__(self, upstream_models=("random_predictor",), model_prs=None, digests=None, gh_problem=None):
        super().__init__()
        self.gh_problem = gh_problem
        self.upstream_models = set(upstream_models)
        self.model_prs = model_prs or {}
        self.digests = digests or {}
        self.issues: list[tuple[str, str]] = []
        self.opened_prs: list[tuple[str, Path, str, str]] = []
        self.ready_checked = False

    def ensure_ready(self):
        self.ready_checked = True

    def unavailable(self):
        return self.gh_problem

    def public_has_model(self, model):
        return model in self.upstream_models

    def has_model(self, model):
        return model in self.upstream_models

    def find_model_pr(self, model):
        return self.model_prs.get(model)

    def find_issue(self, digest):
        return self.digests.get(digest)

    def open_model_pr(self, model, model_dir, title, body):
        self.opened_prs.append((model, model_dir, title, body))
        return f"https://github.com/x/y/pull/{len(self.opened_prs)}"

    def open_issue(self, title, body):
        self.issues.append((title, body))
        return f"https://github.com/x/y/issues/{len(self.issues)}", True


@pytest.fixture
def results_dir(tmp_path: Path) -> Path:
    assert len(MIMIC_TASKS) >= 2
    for i, task in enumerate(MIMIC_TASKS[:2]):
        write_result(tmp_path / "results" / str(i) / "result.json", task)
    return tmp_path / "results"


def run_submit(*args, **kwargs) -> tuple[int, str]:
    lines: list[str] = []
    code = submit(*args, out=lines.append, **kwargs)
    return code, "\n".join(lines)


def test_dry_run_opens_nothing(results_dir: Path):
    gh = FakeGitHub()
    code, out = run_submit([results_dir], github=gh)
    assert code == 0
    assert gh.issues == [] and gh.opened_prs == []
    assert "2 result(s) are valid." in out
    assert "Open issue: [Result Submission] random_predictor: 2 results on MIMIC-IV (2 result(s))" in out
    assert "Dry run" in out


def test_yes_opens_one_batch_issue_the_workflow_accepts(results_dir: Path):
    gh = FakeGitHub()
    code, _ = run_submit([results_dir], github=gh, yes=True, reason="hardware", notes="1x H100")
    assert code == 0
    assert len(gh.issues) == 1
    title, body = gh.issues[0]
    assert title.startswith("[Result Submission] random_predictor")
    # What the upload workflow does with the body.
    results = validate_submission(extract_result_dict_from_issue_body(body))
    assert [r.task for r in results] == MIMIC_TASKS[:2]
    assert all(r.submission == {"reason": "hardware", "notes": "1x H100"} for r in results)
    assert "### Submission reason\n\nRerun on different hardware or software" in body
    assert "### Description\n\n1x H100" in body
    assert len(re.findall(r"`meds-dev-[0-9a-f]{16}`", body)) == 2  # the two digests


def test_one_issue_per_result(results_dir: Path):
    gh = FakeGitHub()
    run_submit([results_dir], github=gh, yes=True, one_per_result=True)
    assert len(gh.issues) == 2
    assert gh.issues[0][0] == f"[Result Submission] random_predictor on MIMIC-IV: {MIMIC_TASKS[0]}"
    assert isinstance(extract_result_dict_from_issue_body(gh.issues[0][1]), dict)


def test_already_submitted_results_are_skipped_unless_forced(results_dir: Path):
    gh = FakeGitHub()
    run_submit([results_dir], github=gh, yes=True, one_per_result=True)
    digest = gh.issues[0][1].rsplit("`", 2)[-2]
    gh = FakeGitHub(digests={digest: "https://github.com/x/y/issues/7"})
    _, out = run_submit([results_dir], github=gh, yes=True, one_per_result=True)
    assert len(gh.issues) == 1
    assert "already submitted: https://github.com/x/y/issues/7" in out
    gh = FakeGitHub(digests={digest: "https://github.com/x/y/issues/7"})
    run_submit([results_dir], github=gh, yes=True, one_per_result=True, force=True)
    assert len(gh.issues) == 2


def test_an_invalid_result_stops_everything(results_dir: Path):
    write_result(results_dir / "bad" / "result.json", MIMIC_TASKS[0], dataset="NOT_A_DATASET")
    write_result(results_dir / "bad2" / "result.json", MIMIC_TASKS[0], submission={"reason": "because"})
    gh = FakeGitHub()
    code, out = run_submit([results_dir], github=gh, yes=True)
    assert code == 1
    assert f"task {MIMIC_TASKS[0]} does not support dataset NOT_A_DATASET" in out
    assert "submission.reason must be one of" in out
    assert gh.issues == [] and not gh.ready_checked


def test_unknown_model_without_its_folder(tmp_path: Path):
    write_result(tmp_path / "r.json", MIMIC_TASKS[0], model="my_new_model")
    with pytest.raises(SubmitError, match="--model-dir"):
        run_submit([tmp_path / "r.json"], github=FakeGitHub())


@pytest.fixture
def model_dir(tmp_path: Path) -> Path:
    folder = tmp_path / "my_new_model"
    source = MODELS["random_predictor"]["model_dir"]
    shutil.copytree(source, folder, ignore=shutil.ignore_patterns("__pycache__"))
    (folder / "requirements.txt").write_text("numpy\n")
    return folder


def test_a_new_model_gets_its_pull_request_and_its_results_wait(tmp_path: Path, model_dir: Path):
    for task in MIMIC_TASKS[:2]:
        write_result(tmp_path / "results" / task / "result.json", task, model="my_new_model")
    gh = FakeGitHub()
    code, out = run_submit([tmp_path / "results"], model_dir=model_dir, github=gh)
    assert code == 0 and gh.opened_prs == []
    assert "Open a pull request that adds model my_new_model" in out

    code, out = run_submit([tmp_path / "results"], model_dir=model_dir, github=gh, yes=True)
    assert code == 0
    assert gh.issues == []
    (model, folder, title, body) = gh.opened_prs[0]
    assert (model, folder, title) == ("my_new_model", model_dir, "Add model my_new_model")
    assert f"- MIMIC-IV · {MIMIC_TASKS[0]}" in body
    assert "run this command again once it is merged" in out


def test_an_open_model_pull_request_is_reused(tmp_path: Path, model_dir: Path):
    write_result(tmp_path / "r.json", MIMIC_TASKS[0], model="my_new_model")
    gh = FakeGitHub(model_prs={"my_new_model": "https://github.com/x/y/pull/9"})
    code, out = run_submit([tmp_path / "r.json"], model_dir=model_dir, github=gh, yes=True)
    assert code == 0 and gh.opened_prs == [] and gh.issues == []
    assert "https://github.com/x/y/pull/9" in out


def test_a_model_pr_without_results(model_dir: Path):
    gh = FakeGitHub()
    code, out = run_submit([], model_dir=model_dir, github=gh)
    assert code == 0 and gh.opened_prs == [] and "Dry run" in out
    code, out = run_submit([], model_dir=model_dir, github=gh, yes=True, model="my/new_model")
    assert code == 0
    (model, folder, title, body) = gh.opened_prs[0]
    assert (model, folder, title) == ("my/new_model", model_dir, "Add model my/new_model")
    assert "Results waiting" not in body


def test_a_model_pr_without_results_needs_a_new_model(model_dir: Path):
    with pytest.raises(SubmitError, match="already has model random_predictor"):
        run_submit([], model_dir=model_dir, model="random_predictor", github=FakeGitHub())
    with pytest.raises(SubmitError, match="--model-dir"):
        run_submit([], github=FakeGitHub())
    code, out = run_submit(
        [], model_dir=model_dir, github=FakeGitHub(model_prs={"my_new_model": "https://pr/3"})
    )
    assert code == 0 and "https://pr/3" in out


def test_a_model_folder_with_weights_is_refused(tmp_path: Path, model_dir: Path):
    (model_dir / "weights.bin").write_bytes(b"0" * 1_000_001)
    write_result(tmp_path / "r.json", MIMIC_TASKS[0], model="my_new_model")
    with pytest.raises(SubmitError, match="not its weights"):
        run_submit([tmp_path / "r.json"], model_dir=model_dir, github=FakeGitHub())


class FakeRun:
    """Stands in for `run`: answers each command from `answers` (by its first words) and records it."""

    def __init__(self, answers: dict[tuple[str, ...], subprocess.CompletedProcess]):
        self.answers = answers
        self.calls: list[list[str]] = []

    def __call__(self, cmd, check=True, cwd=None):
        cmd = list(cmd)
        self.calls.append(cmd)
        if cmd[:2] == ["git", "clone"]:
            (Path(cmd[-1]) / "src" / "MEDS_DEV" / "models").mkdir(parents=True)
        for prefix, proc in self.answers.items():
            if tuple(cmd[: len(prefix)]) == prefix:
                if check and proc.returncode != 0:
                    raise SubmitError(proc.stderr)
                return proc
        return subprocess.CompletedProcess(cmd, 0, "", "")


def done(stdout: str = "", returncode: int = 0, stderr: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def test_github_has_model(monkeypatch):
    fake = FakeRun({("gh", "api"): done(returncode=1, stderr="gh: Not Found (HTTP 404)")})
    monkeypatch.setattr(submit_module, "run", fake)
    assert GitHub().has_model("my_model") is False
    assert fake.calls[0][2].endswith("src/MEDS_DEV/models/my_model/model.yaml?ref=dev")
    monkeypatch.setattr(submit_module, "run", FakeRun({}))
    assert GitHub().has_model("my_model") is True
    monkeypatch.setattr(submit_module, "run", FakeRun({("gh", "api"): done(returncode=1, stderr="timeout")}))
    with pytest.raises(SubmitError, match="timeout"):
        GitHub().has_model("my_model")


def test_github_finds_model_prs_and_issues(monkeypatch):
    prs = [
        {"url": "u1", "files": [{"path": "README.md"}]},
        {"url": "u2", "files": [{"path": "src/MEDS_DEV/models/my_model/model.yaml"}]},
    ]
    fake = FakeRun({("gh", "pr", "list"): done(json.dumps(prs)), ("gh", "issue", "list"): done("[]")})
    monkeypatch.setattr(submit_module, "run", fake)
    assert GitHub().find_model_pr("my_model") == "u2"
    assert GitHub().find_model_pr("other") is None
    assert GitHub().find_issue("meds-dev-0123") is None
    assert '"meds-dev-0123" in:body' in fake.calls[-1]


def test_github_open_issue_when_the_label_is_dropped(monkeypatch):
    fake = FakeRun(
        {
            ("gh", "issue", "create"): done("https://github.com/x/y/issues/5\n"),
            ("gh", "issue", "view"): done(json.dumps({"labels": []})),
        }
    )
    monkeypatch.setattr(submit_module, "run", fake)
    url, labelled = GitHub().open_issue("t", "body")
    assert (url, labelled) == ("https://github.com/x/y/issues/5", False)
    assert RESULT_LABEL in fake.calls[0]
    assert fake.calls[-1][:3] == ["gh", "issue", "comment"]


def test_github_open_issue_with_its_label(monkeypatch):
    fake = FakeRun(
        {
            ("gh", "issue", "create"): done("https://github.com/x/y/issues/6\n"),
            ("gh", "issue", "view"): done(json.dumps({"labels": [{"name": RESULT_LABEL}]})),
        }
    )
    monkeypatch.setattr(submit_module, "run", fake)
    assert GitHub().open_issue("t", "body") == ("https://github.com/x/y/issues/6", True)
    assert not any(c[:3] == ["gh", "issue", "comment"] for c in fake.calls)


def test_github_open_model_pr(monkeypatch, model_dir: Path):
    fake = FakeRun(
        {
            ("gh", "api", "user"): done("octocat\n"),
            ("gh", "pr", "create"): done("https://github.com/x/y/pull/3\n"),
        }
    )
    monkeypatch.setattr(submit_module, "run", fake)
    url = GitHub().open_model_pr("my_new_model", model_dir, "Add model my_new_model", "body")
    assert url == "https://github.com/x/y/pull/3"
    commands = [" ".join(c) for c in fake.calls]
    assert any(c.startswith("gh repo fork Medical-Event-Data-Standard/MEDS-DEV") for c in commands)
    push = next(c for c in fake.calls if "push" in c)
    assert "credential.helper=!gh auth git-credential" in push
    assert push[-2:] == ["https://github.com/octocat/MEDS-DEV.git", "HEAD:refs/heads/add-model/my_new_model"]
    create = next(c for c in fake.calls if c[:3] == ["gh", "pr", "create"])
    assert create[create.index("--head") + 1] == "octocat:add-model/my_new_model"
    assert create[create.index("--base") + 1] == "dev"


def test_github_ensure_ready(monkeypatch):
    monkeypatch.setattr(submit_module.shutil, "which", lambda _: None)
    with pytest.raises(SubmitError, match="cli.github.com"):
        GitHub().ensure_ready()
    monkeypatch.setattr(submit_module.shutil, "which", lambda _: "gh")
    monkeypatch.setattr(submit_module, "run", FakeRun({("gh", "auth"): done(returncode=1)}))
    with pytest.raises(SubmitError, match="gh auth login"):
        GitHub().ensure_ready()


def test_github_open_issue_retries_without_the_label(monkeypatch):
    fake = FakeRun(
        {
            ("gh", "issue", "view"): done(json.dumps({"labels": []})),
            ("gh", "issue", "comment"): done(),
        }
    )

    def run(cmd, check=True, cwd=None):
        if cmd[:3] == ["gh", "issue", "create"] and RESULT_LABEL in cmd:
            fake.calls.append(list(cmd))
            return done(returncode=1, stderr="could not add label")
        if cmd[:3] == ["gh", "issue", "create"]:
            fake.calls.append(list(cmd))
            return done("https://github.com/x/y/issues/8\n")
        return fake(cmd, check, cwd)

    monkeypatch.setattr(submit_module, "run", run)
    assert GitHub().open_issue("t", "body") == ("https://github.com/x/y/issues/8", False)
    assert RESULT_LABEL not in fake.calls[1]


def test_main_rejects_long_notes(results_dir: Path):
    with pytest.raises(SystemExit, match="at most 280"):
        main([str(results_dir), "--notes", "x" * 281])


def test_main_dry_run(results_dir: Path, monkeypatch, capsys):
    monkeypatch.setattr(submit_module, "GitHub", lambda *a: FakeGitHub())
    with pytest.raises(SystemExit) as e:
        main([str(results_dir), "--reason", "new"])
    assert e.value.code == 0
    assert "Dry run" in capsys.readouterr().out


def test_model_only_names_a_subfolder_model_by_its_path(tmp_path: Path, model_dir: Path):
    nested = tmp_path / "MEDS-DEV" / "src" / "MEDS_DEV" / "models" / "my_family" / "finetune"
    shutil.copytree(model_dir, nested)
    gh = FakeGitHub()
    code, out = run_submit([], model_dir=nested, github=gh, yes=True)
    assert code == 0
    assert gh.opened_prs and gh.opened_prs[0][0] == "my_family/finetune"


def test_without_gh_it_prints_a_filled_in_form_per_result(results_dir: Path):
    gh = FakeGitHub(gh_problem="`gh` is not installed")
    code, out = run_submit([results_dir], github=gh, reason="hardware", notes="1x H100", yes=True)
    assert code == 0 and gh.issues == [] and gh.opened_prs == []
    assert "Not using GitHub directly: `gh` is not installed" in out
    urls = [
        line.strip()
        for line in out.splitlines()
        if line.strip().startswith("https://github.com/") and "issues/new" in line
    ]
    assert len(urls) == 2
    from urllib.parse import parse_qs, urlsplit

    q = parse_qs(urlsplit(urls[0]).query)
    assert q["template"] == ["benchmark-result.yml"] and q["model"] == ["random_predictor"]
    assert q["reason"] == ["Rerun on different hardware or software"]
    assert json.loads(q["result"][0])["submission"]["notes"] == "1x H100"
    assert "already submitted" in out


def test_without_gh_a_new_model_gets_the_steps_for_its_pull_request(tmp_path: Path, model_dir: Path):
    write_result(tmp_path / "r.json", MIMIC_TASKS[0], model="my_new_model")
    gh = FakeGitHub(gh_problem="`gh` is not logged in")
    code, out = run_submit([tmp_path / "r.json"], model_dir=model_dir, github=gh)
    assert code == 0 and gh.opened_prs == []
    assert "git checkout -b add-model/my_new_model origin/dev" in out
    assert "compare/dev...YOUR_GITHUB_USER:add-model/my_new_model?expand=1" in out
    assert "issues/new" not in out

    code, out = run_submit([], model_dir=model_dir, github=gh)
    assert code == 0 and "cp -r " in out and "add-model/my_new_model" in out


def test_public_has_model_reads_the_public_repository(monkeypatch):
    import urllib.error
    import urllib.request

    seen = []

    class Ok:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout):
        seen.append(req.full_url)
        if "missing" in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)
        if "offline" in req.full_url:
            raise urllib.error.URLError("no network")
        return Ok()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    gh = GitHub()
    assert gh.public_has_model("random_predictor") is True
    assert gh.public_has_model("missing") is False
    assert gh.public_has_model("offline") is None
    assert seen[0].endswith(
        "/Medical-Event-Data-Standard/MEDS-DEV/dev/src/MEDS_DEV/models/random_predictor/model.yaml"
    )
