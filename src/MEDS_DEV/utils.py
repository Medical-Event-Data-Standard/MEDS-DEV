import contextlib
import dataclasses
import hashlib
import logging
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import validators
from omegaconf import DictConfig, ListConfig

logger = logging.getLogger(__name__)


def is_valid_email(email: str) -> bool:
    """A simple function to check if an email address is valid.

    Could be replaced with a more robust solution, such as the one provided by the `email-validator` package.

    Args:
        email: Email address to validate.

    Returns:
        True if the email address is valid, False otherwise.

    Examples:
        >>> is_valid_email("foo@bar.com")
        True
        >>> is_valid_email("foo@bar")
        False
        >>> is_valid_email("foobar.com")
        False
    """
    return bool(validators.email(email))


def is_valid_url(url: str) -> bool:
    """Check if a URL is valid.

    Adds 'https://' if the URL is not valid then tries to validate the URL.

    Args:
        url: URL to validate.

    Returns:
        True if the URL is a valid url (though it need not be reachable or exist), False otherwise.

    Examples:
        >>> is_valid_url("https://www.example.com")
        True
        >>> is_valid_url("www.example.com")
        True
        >>> is_valid_url("example.com")
        True
        >>> is_valid_url("example")
        False
    """
    if urlparse(url).scheme == "":
        url = f"https://{url}"

    return bool(validators.url(url))


@dataclasses.dataclass
class Contact:
    """Type-safe representation of a contact person in task, dataset, or model metadata.

    Attributes:
        name: Name of the contact person.
        email: Email address of the contact person. Optional.
        github_username: GitHub username of the contact person. Optional.

    Examples:
        >>> Contact(name="John Doe")
        Contact(name='John Doe', email=None, github_username=None)
        >>> Contact(name="John Doe", email="foo@bar.com", github_username="johndoe")
        Contact(name='John Doe', email='foo@bar.com', github_username='johndoe')
        >>> Contact(name=None)
        Traceback (most recent call last):
            ...
        ValueError: 'name' must be a string. Got None
        >>> Contact(name="foo", email=3)
        Traceback (most recent call last):
            ...
        ValueError: If specified, 'email' must be a string. Got 3
        >>> Contact(name="John Doe", email="foobar")
        Traceback (most recent call last):
            ...
        ValueError: If specified, 'email' must be a valid email address. Got foobar
        >>> Contact(name="John Doe", github_username=3)
        Traceback (most recent call last):
            ...
        ValueError: If specified, 'github_username' must be a string. Got 3
    """

    name: str
    email: str | None = None
    github_username: str | None = None

    def __post_init__(self):
        if type(self.name) is not str:
            raise ValueError(f"'name' must be a string. Got {self.name}")
        if self.email is not None:
            if type(self.email) is not str:
                raise ValueError(f"If specified, 'email' must be a string. Got {self.email}")
            if not is_valid_email(self.email):
                raise ValueError(f"If specified, 'email' must be a valid email address. Got {self.email}")
        if self.github_username is not None and type(self.github_username) is not str:
            raise ValueError(f"If specified, 'github_username' must be a string. Got {self.github_username}")


@dataclasses.dataclass
class Metadata:
    """Type-safe representation of shared metadata for a task, dataset, or model.

    Attributes:
        description: Description of the task, dataset, or model.
        contacts: List of contact persons for the task, dataset, or model. Must have at least one contact.
        links: Optional list of links to additional resources.
        display_name: Optional human-readable name, e.g. ``"MEDS-Tab (large)"`` for the model
            ``meds_tab/large``, for places such as the MEDS-DEV website to show instead of the entity's key.
            Commands, results and URLs keep using the key.

    Examples:
        >>> Metadata(description="foo", contacts=[Contact(name="bar")]) # doctest: +NORMALIZE_WHITESPACE
        Metadata(description='foo',
                 contacts=[Contact(name='bar', email=None, github_username=None)],
                 links=None,
                 display_name=None)
        >>> Metadata(description="foo", contacts=[{"name": "bar"}]) # doctest: +NORMALIZE_WHITESPACE
        Metadata(description='foo',
                 contacts=[Contact(name='bar', email=None, github_username=None)],
                 links=None,
                 display_name=None)
        >>> Metadata(
        ...     description="foo", contacts=[{"name": "bar"}], links=["www.example.com"]
        ... ) # doctest: +NORMALIZE_WHITESPACE
        Metadata(description='foo',
                 contacts=[Contact(name='bar', email=None, github_username=None)],
                 links=['www.example.com'],
                 display_name=None)
        >>> Metadata(description="foo", contacts=[{"name": "bar"}], display_name="Foo (tiny)").display_name
        'Foo (tiny)'
        >>> Metadata(description="foo", contacts=[{"name": "bar"}]).display_name is None
        True
        >>> Metadata(description=None, contacts=[Contact(name="bar")])
        Traceback (most recent call last):
            ...
        ValueError: 'description' must be a string. Got None
        >>> Metadata(description="foo", contacts=None)
        Traceback (most recent call last):
            ...
        ValueError: 'contacts' must be a list. Got None
        >>> Metadata(description="foo", contacts=[None])
        Traceback (most recent call last):
            ...
        ValueError: Contact at index 0 must be a Contact or dictionary. Got <class 'NoneType'>
        >>> Metadata(description="foo", contacts=[{"baz": "bar"}])
        Traceback (most recent call last):
            ...
        ValueError: Contact at index 0 is invalid...
        >>> Metadata(description="foo", contacts=[{"name": "bar"}], links=3)
        Traceback (most recent call last):
            ...
        ValueError: If specified, 'links' must be a list. Got 3
        >>> Metadata(description="foo", contacts=[{"name": "bar"}], links=[3])
        Traceback (most recent call last):
            ...
        ValueError: Link at index 0 must be a string. Got <class 'int'>
        >>> Metadata(description="foo", contacts=[{"name": "bar"}], links=["3"])
        Traceback (most recent call last):
            ...
        ValueError: Link at index 0 must be a valid URL. Got 3
        >>> Metadata(description="foo", contacts=[{"name": "bar"}], display_name=3)
        Traceback (most recent call last):
            ...
        ValueError: If specified, 'display_name' must be a string. Got 3
        >>> Metadata(description="foo", contacts=[{"name": "bar"}], display_name="  ")
        Traceback (most recent call last):
            ...
        ValueError: If specified, 'display_name' must not be empty.
    """

    description: str
    contacts: list[Contact]
    links: list[str] | None = None
    display_name: str | None = None

    def __post_init__(self):
        if type(self.description) is not str:
            raise ValueError(f"'description' must be a string. Got {self.description}")
        if not isinstance(self.contacts, list | ListConfig):
            raise ValueError(f"'contacts' must be a list. Got {self.contacts}")
        if len(self.contacts) == 0:
            raise ValueError("'contacts' must have at least one contact.")
        for i, contact in enumerate(self.contacts):
            if isinstance(contact, dict | DictConfig):
                try:
                    contact = Contact(**contact)
                except Exception as e:
                    raise ValueError(f"Contact at index {i} is invalid") from e
                self.contacts[i] = contact
            elif not isinstance(contact, Contact):
                raise ValueError(f"Contact at index {i} must be a Contact or dictionary. Got {type(contact)}")
        if self.links is not None:
            if not isinstance(self.links, list | ListConfig):
                raise ValueError(f"If specified, 'links' must be a list. Got {self.links}")
            for i, link in enumerate(self.links):
                if type(link) is not str:
                    raise ValueError(f"Link at index {i} must be a string. Got {type(link)}")
                if not is_valid_url(link):
                    raise ValueError(f"Link at index {i} must be a valid URL. Got {link}")
        if self.display_name is not None:
            if type(self.display_name) is not str:
                raise ValueError(f"If specified, 'display_name' must be a string. Got {self.display_name}")
            if not self.display_name.strip():
                raise ValueError("If specified, 'display_name' must not be empty.")


def get_venv_bin_path(venv_dir: str | Path) -> Path:
    """Get the bin/Scripts directory of the virtual environment.

    Args:
        venv_dir: Path to the virtual environment's root directory.

    Returns:
        Path to the bin/Scripts directory of the virtual environment, depending on the operating system.

    Examples:
        >>> get_venv_bin_path("path/to/venv")
        PosixPath('path/to/venv/bin')
    """
    # Windows uses "Scripts" instead of "bin"
    # TODO(mmd): Test this properly across operating systems
    if os.name == "nt":  # pragma: no cover
        return Path(venv_dir) / "Scripts"
    else:
        return Path(venv_dir) / "bin"


@contextlib.contextmanager
def tempdir_ctx(cfg: DictConfig) -> Path:
    """Provides a context manager that either yields a temporary directory or a specified directory.

    If a temporary directory is used, it is removed after the context manager exits. Pre-specified directories
    are not removed. The utility of this function is largely to normalize the interface through which
    directory contexts are used when running commands.

    Args:
        cfg: Configuration dictionary that may contain a "temp_dir" key. If the key is present, the specified
             directory is used as the temporary directory. If the key is not present or has a `None` value, a
             temporary directory is created.

    Yields:
        Path to the temporary directory. The returned directory is guaranteed to exist.

    Examples:
        >>> with tempdir_ctx({"temp_dir": None}) as temp_dir:
        ...     print(temp_dir)
        /tmp/...

    We can also specify a directory to use as the temporary directory (in this test, that directory is
    likewise specified within a temporary directory, just to ensure the test cleans up after itself; the
    specified directory can be anything):
        >>> with tempfile.TemporaryDirectory() as root:
        ...     temp_dir = Path(root) / "temp_dir"
        ...     assert not temp_dir.exists()
        ...     with tempdir_ctx({"temp_dir": str(temp_dir)}) as temp_dir:
        ...         print(str(temp_dir.relative_to(Path(root))))
        ...         assert temp_dir.exists()
        ...     assert temp_dir.exists()
        temp_dir
    """
    temp_dir = cfg.get("temp_dir", None)
    if temp_dir is None:
        with tempfile.TemporaryDirectory() as temp_dir:
            yield Path(temp_dir)
    else:
        temp_dir = Path(temp_dir)
        temp_dir.mkdir(exist_ok=True, parents=True)
        yield temp_dir


def install_venv(venv_dir: Path, requirements: str | Path, python: str | None = None) -> Path:
    """Create a virtual environment and install requirements using uv.

    Args:
        venv_dir: Path where the virtual environment will be created.
        requirements: Path to a requirements.txt file.
        python: Python version or path for the venv (e.g. "3.11", "/usr/bin/python3.11").
            Defaults to the current interpreter.

    >>> import tempfile, os
    >>> with tempfile.TemporaryDirectory() as d:
    ...     req = os.path.join(d, "requirements.txt")
    ...     _ = open(req, "w").write("")
    ...     venv = os.path.join(d, "venv")
    ...     bp = install_venv(Path(venv), req)
    ...     (bp / "python").exists()
    True
    """
    logger.info(f"Installing requirements from {requirements} into virtual environment.")

    uv_path = shutil.which("uv")
    if not uv_path:
        raise RuntimeError("uv is required but not found on PATH. Install it with: pip install uv")

    venv_cmd: list[str] = [uv_path, "venv", "--clear", str(venv_dir)]
    if python:
        venv_cmd.extend(["--python", python])
    else:
        venv_cmd.extend(["--python", sys.executable])
    subprocess.run(venv_cmd, check=True)

    venv_bin_path = get_venv_bin_path(venv_dir)
    venv_python = venv_bin_path / "python"
    if not venv_python.exists():
        raise RuntimeError(f"Virtual environment python {venv_python} does not exist!")

    subprocess.run(
        [uv_path, "pip", "install", "-r", str(requirements), "--python", str(venv_python)],
        check=True,
    )

    logger.info(f"Installed requirements from {requirements} into virtual environment.")
    return venv_bin_path


def file_hash(filepath, algorithm="sha256", chunk_size=4096):
    hash_func = hashlib.new(algorithm)
    with open(filepath, "rb") as file:
        for chunk in iter(lambda: file.read(chunk_size), b""):
            hash_func.update(chunk)
    return hash_func.hexdigest()


def clear_output_dir(output_dir: Path, keep: tuple[str, ...] = (".logs",)) -> None:
    """Deletes the contents of `output_dir`, except for the top-level entries named in `keep`.

    The MEDS-DEV entry points write their Hydra logs to `${output_dir}/.logs`, and those log files stay open
    while the command runs. Deleting them would discard the current run's logs and, on network filesystems
    such as NFS, fails with `OSError: [Errno 39] Directory not empty` because open files that are deleted get
    renamed to `.nfs*` placeholders instead of being removed. So `.logs` is kept by default.

    Args:
        output_dir: The directory to clear. It must exist, and is itself not removed.
        keep: Names of top-level entries in `output_dir` to leave in place.

    Examples:
        >>> with tempfile.TemporaryDirectory() as root:
        ...     output_dir = Path(root)
        ...     (output_dir / ".logs").mkdir()
        ...     _ = (output_dir / ".logs" / "run.log").write_text("log")
        ...     (output_dir / "data").mkdir()
        ...     _ = (output_dir / "data" / "0.parquet").write_text("data")
        ...     (output_dir / ".done").touch()
        ...     clear_output_dir(output_dir)
        ...     sorted(p.relative_to(output_dir).as_posix() for p in output_dir.rglob("*"))
        ['.logs', '.logs/run.log']
    """
    for path in output_dir.iterdir():
        if path.name in keep:
            continue
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()


@contextlib.contextmanager
def temp_env(
    cfg: DictConfig, requirements: str | Path | None, python: str | None = None
) -> tuple[Path, dict]:
    """Yields a temporary build directory and an environment with `requirements` installed.

    Args:
        cfg: Configuration that may set `temp_dir` (the build directory; see `tempdir_ctx`) and `venv_dir`
            (where the virtual environment lives; by default `.venv` inside the build directory). An
            existing environment is reused if it was built from the same requirements.
        requirements: The requirements file to install into a virtual environment, or `None` to use the
            current environment unchanged.
        python: The Python version (or interpreter path) of the virtual environment; by default it is the
            current interpreter. See `install_venv`.

    Yields:
        The build directory and a copy of `os.environ` whose `PATH` and `VIRTUAL_ENV` point at the virtual
        environment.
    """
    with tempdir_ctx(cfg) as build_temp_dir:
        env = os.environ.copy()
        if requirements is not None:
            if cfg.get("venv_dir", None) is not None:
                venv_dir = Path(cfg.venv_dir)
            else:
                venv_dir = build_temp_dir / ".venv"

            check_fp = venv_dir / f".installed.{file_hash(requirements)}.txt"
            venv_bin_path = get_venv_bin_path(venv_dir)

            if check_fp.exists():
                logger.info(f"Requirements already installed in {venv_dir}.")
            elif venv_bin_path.exists():
                any_check_fp = any(venv_dir.glob(".installed.*.txt"))
                if any_check_fp:
                    logger.warning(
                        f"Virtual environment {venv_dir} exists, but requirements check files differ! "
                        "Overwriting."
                    )
                else:
                    logger.warning(f"{venv_dir} exists but no requirements check files found. Overwriting.")
                shutil.rmtree(venv_dir)

            if not check_fp.exists():
                install_venv(venv_dir, requirements, python)
                check_fp.touch()

            env["VIRTUAL_ENV"] = str(venv_dir.resolve())
            env["PATH"] = f"{venv_bin_path.resolve()!s}{os.pathsep}{env['PATH']}"

        yield build_temp_dir, env


def _run_streaming(cmd, **kwargs) -> subprocess.CompletedProcess:
    """Run `cmd` like `subprocess.run(cmd, capture_output=True, **kwargs)`, but also pass each line of its
    stdout and stderr on to this process's own stdout and stderr as it is written.

    The returned `CompletedProcess` holds the whole output, as with `capture_output=True`, so a failure still
    reports it. Passing it on as it comes makes a long step's progress (e.g., a model's training loss per
    epoch) visible in this process's log while the step runs; with `capture_output=True` alone it only
    appeared if the step failed.

    Examples:
        >>> out = _run_streaming(
        ...     ["bash", "-c", "echo out1; echo err1 >&2; echo out2; exit 3"], shell=False
        ... )
        out1
        out2
        >>> out.returncode, out.stdout, out.stderr
        (3, b'out1\\nout2\\n', b'err1\\n')
    """
    import threading

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kwargs)
    captured = {"stdout": [], "stderr": []}

    def pump(name: str, pipe, sink):
        for line in iter(pipe.readline, b""):
            captured[name].append(line)
            try:
                sink.write(line.decode(errors="replace"))
                sink.flush()
            except (OSError, ValueError):  # a closed or broken sink must not stop the step
                pass
        pipe.close()

    threads = [
        threading.Thread(target=pump, args=("stdout", proc.stdout, sys.stdout), daemon=True),
        threading.Thread(target=pump, args=("stderr", proc.stderr, sys.stderr), daemon=True),
    ]
    for t in threads:
        t.start()
    returncode = proc.wait()
    for t in threads:
        t.join()
    return subprocess.CompletedProcess(
        cmd, returncode, stdout=b"".join(captured["stdout"]), stderr=b"".join(captured["stderr"])
    )


def run_in_env(
    cmd: str,
    output_dir: Path | str,
    env: dict[str, str] | None = None,
    do_overwrite: bool = False,
    cwd: Path | str | None = None,
    run_as_script: bool = True,
) -> subprocess.CompletedProcess:
    if type(output_dir) is str:
        output_dir = Path(output_dir)

    if do_overwrite and output_dir.exists():
        logger.info(f"Clearing existing output directory: {output_dir}")
        clear_output_dir(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    done_file = output_dir / ".done"
    if done_file.is_file():
        logger.info(f"Skipping {cmd} because {done_file} exists.")
        return

    if env is None:
        env = os.environ.copy()

    runner_kwargs = {"env": env}

    if run_as_script:
        script_file = output_dir / "cmd.sh"
        script_lines = ["#!/bin/bash", "set -e"]

        # Activate the venv inside the script too, not just via the PATH in `env`: shell startup files
        # (e.g., an HPC module system's `BASH_ENV`) can reorder PATH before the command runs.
        if env.get("VIRTUAL_ENV", None) is not None:
            activate_fp = Path(env["VIRTUAL_ENV"]) / "bin" / "activate"
            if activate_fp.is_file():
                script_lines.append(f"source {shlex.quote(str(activate_fp))}")

        script_lines.append(cmd)
        script = "\n".join(script_lines)

        if script_file.is_file():
            if script_file.read_text() != script:
                raise RuntimeError(
                    f"Script file {script_file} already exists and is different from the current script. "
                    f"Existing file:\n{script_file.read_text()}\n"
                    f"New script:\n{script}"
                    "Consider running with do_overwrite=True."
                )
            else:
                logger.info(f"(Matching) script file already exists: {script_file}")
        else:
            script_file.write_text(script)

        script_file.chmod(0o755)

        logger.info(f"Running command in {script_file}:\n{script}")

        cmd = ["bash", str(script_file.resolve())]
        cmd_contents_error = script
        runner_kwargs["shell"] = False
    else:
        logger.info(f"Running command:\n{cmd}")
        cmd_contents_error = cmd
        runner_kwargs["shell"] = True

    if cwd is not None:
        runner_kwargs["cwd"] = cwd

    command_out = _run_streaming(cmd, **runner_kwargs)

    command_errored = command_out.returncode != 0
    if command_errored:
        raise RuntimeError(
            f"Command failed with exit code "
            f"{command_out.returncode}:\n"
            f"SCRIPT:\n{cmd_contents_error}\n"
            f"STDERR:\n{command_out.stderr.decode()}\n"
            f"STDOUT:\n{command_out.stdout.decode()}"
        )
    else:
        done_file.touch()

    return command_out
