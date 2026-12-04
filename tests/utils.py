import subprocess
import tempfile
from pathlib import Path

from omegaconf import OmegaConf

NAME_AND_DIR = tuple[str, Path]

KNOWN_FAILURES_FP = Path(__file__).parent / "known_failures.yaml"


def load_known_failures(fp: Path = KNOWN_FAILURES_FP) -> dict[tuple[str, str, str], dict]:
    """Read `known_failures.yaml` into one entry per (model, dataset, task) combination.

    Args:
        fp: The YAML file: a list of entries with `model`, `issue`, `reason`, `run` and `tasks` (a mapping
            from dataset to a list of tasks).

    Returns:
        A dict from (model, dataset, task) to that combination's `issue`, `reason` and `run`.

    Raises:
        ValueError: If a combination is listed more than once.

    Examples:
        >>> with tempfile.NamedTemporaryFile("w", suffix=".yaml") as f:
        ...     _ = f.write('''
        ... - model: m
        ...   issue: 1
        ...   reason: r
        ...   run: false
        ...   tasks: {D: [t1, t2]}
        ... ''')
        ...     f.flush()
        ...     known = load_known_failures(Path(f.name))
        >>> sorted(known)
        [('m', 'D', 't1'), ('m', 'D', 't2')]
        >>> known["m", "D", "t1"]
        {'issue': 1, 'reason': 'r', 'run': False}
    """
    known = {}
    for entry in OmegaConf.to_container(OmegaConf.load(fp)) or []:
        for dataset, tasks in entry["tasks"].items():
            for task in tasks:
                key = (entry["model"], dataset, task)
                if key in known:
                    raise ValueError(f"{key} is listed more than once in {fp}")
                known[key] = {"issue": entry["issue"], "reason": entry["reason"], "run": entry["run"]}
    return known


def dict_to_hydra_kwargs(d: dict[str, str]) -> str:
    """Converts a dictionary to a hydra kwargs string for testing purposes.

    Args:
        d: The dictionary to convert.

    Returns:
        A string representation of the dictionary in hydra kwargs (dot-list) format.

    Raises:
        ValueError: If a key in the dictionary is not dot-list compatible.

    Examples:
        >>> print(" ".join(dict_to_hydra_kwargs({"a": 1, "b": "foo", "c": {"d": 2, "f": ["foo", "bar"]}})))
        a=1 b=foo c.d=2 'c.f=["foo", "bar"]'
        >>> from datetime import datetime
        >>> dict_to_hydra_kwargs({"a": 1, 2: "foo"})
        Traceback (most recent call last):
            ...
        ValueError: Expected all keys to be strings, got 2
        >>> dict_to_hydra_kwargs({"a": datetime(2021, 11, 1)})
        Traceback (most recent call last):
            ...
        ValueError: Unexpected type for value for key a: <class 'datetime.datetime'>: 2021-11-01 00:00:00
    """

    modifier_chars = ["~", "'", "++", "+"]

    out = []
    for k, v in d.items():
        if not isinstance(k, str):
            raise ValueError(f"Expected all keys to be strings, got {k}")
        match v:
            case bool() if v is True:
                out.append(f"{k}=true")
            case bool() if v is False:
                out.append(f"{k}=false")
            case None:
                out.append(f"~{k}")
            case str() | int() | float():
                out.append(f"{k}={v}")
            case dict():
                inner_kwargs = dict_to_hydra_kwargs(v)
                for inner_kv in inner_kwargs:
                    handled = False
                    for mod in modifier_chars:
                        if inner_kv.startswith(mod):
                            out.append(f"{mod}{k}.{inner_kv[len(mod) :]}")
                            handled = True
                            break
                    if not handled:
                        out.append(f"{k}.{inner_kv}")
            case list() | tuple():
                v = list(v)
                v_str_inner = ", ".join(f'"{x}"' for x in v)
                out.append(f"'{k}=[{v_str_inner}]'")
            case _:
                raise ValueError(f"Unexpected type for value for key {k}: {type(v)}: {v}")

    return out


def run_command(
    script: Path | str,
    test_name: str,
    hydra_kwargs: dict[str, str] | None = None,
    config_name: str | None = None,
    should_error: bool = False,
    want_err_msg: str | None = None,
    do_use_config_yaml: bool = False,
):
    script = ["python", str(script.resolve())] if isinstance(script, Path) else [script]
    command_parts = script

    err_cmd_lines = []

    if config_name is not None and not config_name.startswith("_"):
        config_name = f"_{config_name}"

    if hydra_kwargs is None:
        hydra_kwargs = {}

    if do_use_config_yaml:
        if config_name is None:
            raise ValueError("config_name must be provided if do_use_config_yaml is True.")

        conf = OmegaConf.create(
            {
                "defaults": [config_name],
                **hydra_kwargs,
            }
        )

        conf_dir = tempfile.TemporaryDirectory()
        conf_path = Path(conf_dir.name) / "config.yaml"
        OmegaConf.save(conf, conf_path)

        command_parts.extend(
            [
                f"--config-path={conf_path.parent.resolve()!s}",
                "--config-name=config",
                "'hydra.searchpath=[pkg://MEDS_transforms.configs]'",
            ]
        )
        err_cmd_lines.append(f"Using config yaml:\n{OmegaConf.to_yaml(conf)}")
    else:
        if config_name is not None:
            command_parts.append(f"--config-name={config_name}")
        command_parts.append(" ".join(dict_to_hydra_kwargs(hydra_kwargs)))

    full_cmd = " ".join(command_parts)
    err_cmd_lines.append(f"Running command: {full_cmd}")
    command_out = subprocess.run(full_cmd, shell=True, capture_output=True)

    command_errored = command_out.returncode != 0

    stderr = command_out.stderr.decode()
    err_cmd_lines.append(f"stderr:\n{stderr}")
    stdout = command_out.stdout.decode()
    err_cmd_lines.append(f"stdout:\n{stdout}")

    if should_error:
        err_cmd_str = "\n".join(err_cmd_lines)
        if not command_errored:
            if do_use_config_yaml:
                conf_dir.cleanup()
            raise AssertionError(f"{test_name} failed as command did not error when expected!\n{err_cmd_str}")
        if want_err_msg is not None and want_err_msg not in stderr:
            if do_use_config_yaml:
                conf_dir.cleanup()
            raise AssertionError(
                f"{test_name} failed as expected error message not found in stderr!\n{err_cmd_str}"
            )
    elif not should_error and command_errored:
        if do_use_config_yaml:
            conf_dir.cleanup()
        raise AssertionError(
            f"{test_name} failed as command errored when not expected!\n" + "\n".join(err_cmd_lines)
        )
    if do_use_config_yaml:
        conf_dir.cleanup()
    return stderr, stdout
