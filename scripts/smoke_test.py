#!/usr/bin/env python
"""Check that a MEDS-DEV model, dataset, or task works end to end, on a demo or a local dataset.

This chains the MEDS-DEV command line tools, running only as much of the chain as you ask for:

    meds-dev-dataset  ->  meds-dev-task  ->  meds-dev-model  ->  meds-dev-evaluation
      (--dataset)          (--task)          (--model)

By default it builds a demo dataset (MIMIC-IV or eICU), so nothing but an internet connection is needed. Point
`--dataset_dir` at any MEDS dataset you already have on disk to use that instead.

Examples:
    # Everything with the defaults: MIMIC-IV demo, mortality/in_icu/first_24h, random_predictor
    python scripts/smoke_test.py

    # A model on a task (the demo dataset is chosen from the datasets the task supports)
    python scripts/smoke_test.py --model meds_tab/large --task readmission/icu/30d

    # A task on the eICU demo (builds the dataset and extracts the labels; no model)
    python scripts/smoke_test.py --dataset eICU --task readmission/icu/30d

    # A dataset only (builds its demo)
    python scripts/smoke_test.py --dataset eICU

    # A model on a registered dataset you already built locally (e.g. the full data)
    python scripts/smoke_test.py --dataset MIMIC-IV --dataset_dir /data/mimic-iv_meds --model random_predictor

    # A model on your own, unregistered MEDS dataset
    python scripts/smoke_test.py --dataset my_site --dataset_dir /data/my_site_meds \
        --predicates_path /data/my_site_predicates.yaml \
        --task mortality/in_icu/first_24h --model random_predictor

Outputs go to `--work_dir` (default `./smoke_test`), one folder per dataset. The MEDS-DEV tools skip work that
already finished there, so rerunning is quick; pass `--overwrite` to redo everything, or `--dry_run` to only
print the commands.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import shlex
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_DATASET = "MIMIC-IV"
DEFAULT_TASK = "mortality/in_icu/first_24h"
DEFAULT_MODEL = "random_predictor"


@dataclass
class Step:
    name: str
    cmd: list[str]
    output_dir: Path
    seconds: float | None = None
    ok: bool | None = None


@dataclass
class Plan:
    dataset: str
    dataset_dir: Path
    build_demo: bool
    task: str | None
    model: str | None
    root: Path
    steps: list[Step] = field(default_factory=list)


def hydra_overrides(**kwargs) -> list[str]:
    """Turn keyword arguments into Hydra command line overrides, skipping `None` values.

    Examples:
        >>> hydra_overrides(dataset="MIMIC-IV", demo=True, raw_input_dir=None, output_dir=Path("/tmp/x"))
        ['dataset=MIMIC-IV', 'demo=true', 'output_dir=/tmp/x']
    """
    out = []
    for k, v in kwargs.items():
        if v is None:
            continue
        if isinstance(v, bool):
            v = str(v).lower()
        out.append(f"{k}={v}")
    return out


def check_name(kind: str, name: str, registry: dict) -> None:
    """Exit with a helpful message if `name` is not in the registry.

    Examples:
        >>> check_name("model", "random_predictor", {"random_predictor": {}})
        >>> check_name("model", "random_predicter", {"random_predictor": {}})
        Traceback (most recent call last):
            ...
        SystemExit: Unknown model 'random_predicter'. Did you mean: random_predictor?
    """
    if name in registry:
        return
    close = difflib.get_close_matches(name, list(registry), n=3, cutoff=0.5)
    hint = f" Did you mean: {', '.join(close)}?" if close else f" Known: {', '.join(sorted(registry))}."
    raise SystemExit(f"Unknown {kind} {name!r}.{hint}")


def safe_name(name: str) -> str:
    """A task or model name as a single folder name.

    Examples:
        >>> safe_name("mortality/in_icu/first_24h")
        'mortality__in_icu__first_24h'
    """
    return name.replace("/", "__")


def check_dataset_name(name: str) -> None:
    """Exit unless `name` can be used as a single folder name (it becomes part of the output paths).

    Examples:
        >>> check_dataset_name("MIMIC-IV")
        >>> check_dataset_name("my_site.v2")
        >>> check_dataset_name("../elsewhere")
        Traceback (most recent call last):
            ...
        SystemExit: Dataset name '../elsewhere' must be letters, digits, '.', '_' or '-' (no paths).
        >>> check_dataset_name("/abs")
        Traceback (most recent call last):
            ...
        SystemExit: Dataset name '/abs' must be letters, digits, '.', '_' or '-' (no paths).
    """
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) or ".." in name:
        raise SystemExit(f"Dataset name {name!r} must be letters, digits, '.', '_' or '-' (no paths).")


def local_source(dataset_dir: Path) -> str:
    """The work-folder suffix for a local dataset: its folder name plus a digest of its full path.

    The digest keeps two datasets whose folders share a name (e.g. `/data/v1/MEDS` and `/data/v2/MEDS`) from
    sharing a work folder, where the second run would reuse the first one's finished steps.

    Examples:
        >>> local_source(Path("/data/v1/MEDS"))
        'MEDS-fb5ec986'
        >>> local_source(Path("/data/v2/MEDS")) != local_source(Path("/data/v1/MEDS"))
        True
    """
    return f"{safe_name(dataset_dir.name)}-{hashlib.sha256(str(dataset_dir).encode()).hexdigest()[:8]}"


def make_plan(args: argparse.Namespace) -> Plan:
    from MEDS_DEV import DATASETS, MODELS, TASKS

    demo_datasets = [n for n, d in DATASETS.items() if "build_demo" in (d.get("commands") or {})]
    nothing_given = not (args.dataset or args.task or args.model)
    model = args.model or (DEFAULT_MODEL if nothing_given else None)
    if model:
        check_name("model", model, MODELS)

    task = args.task
    if task:
        check_name("task", task, TASKS)

    # The dataset: a local MEDS dataset, or a demo to build.
    dataset = args.dataset
    if dataset:
        check_dataset_name(dataset)
    if args.dataset_dir:
        if not dataset:
            raise SystemExit("--dataset_dir needs --dataset (the dataset's name, registered or your own).")
        dataset_dir = args.dataset_dir.expanduser().resolve()
        if not (dataset_dir / "data").is_dir() or not (dataset_dir / "metadata").is_dir():
            raise SystemExit(f"{dataset_dir} is not a MEDS dataset (no data/ and metadata/ folders).")
        if dataset not in DATASETS and not args.predicates_path and (task or model):
            raise SystemExit(
                f"{dataset!r} is not a registered dataset, "
                "so pass --predicates_path with its ACES predicates."
            )
        build_demo = False
    else:
        if not dataset:
            supported = TASKS[task]["metadata"].supported_datasets if task else [DEFAULT_DATASET]
            candidates = [d for d in [DEFAULT_DATASET, *demo_datasets] if d in supported]
            if not candidates:
                raise SystemExit(
                    f"Task {task!r} supports no dataset with a demo ({', '.join(demo_datasets)}). "
                    "Use --dataset and --dataset_dir to run it on a dataset you have locally."
                )
            dataset = candidates[0]
        check_name("dataset", dataset, DATASETS)
        if dataset not in demo_datasets:
            raise SystemExit(
                f"{dataset} has no demo to build (demos: {', '.join(demo_datasets)}). "
                f"Build it with meds-dev-dataset and pass the result as --dataset_dir."
            )
        dataset_dir = None  # set below, under the work dir
        build_demo = True

    # The task: needed for a model; otherwise only when asked for.
    if model and not task:
        registered = dataset in DATASETS
        supported_tasks = sorted(n for n, t in TASKS.items() if dataset in t["metadata"].supported_datasets)
        if not registered or DEFAULT_TASK in supported_tasks or not supported_tasks:
            task = DEFAULT_TASK
        else:
            task = supported_tasks[0]
    if task and dataset in DATASETS and dataset not in TASKS[task]["metadata"].supported_datasets:
        print(
            f"Warning: task {task!r} does not list {dataset} as supported; label extraction may fail.",
            file=sys.stderr,
        )

    source = "demo" if build_demo else local_source(dataset_dir)
    root = args.work_dir.expanduser().resolve() / f"{dataset}-{source}"
    if build_demo:
        dataset_dir = root / "dataset"

    plan = Plan(dataset, dataset_dir, build_demo, task, model, root)
    predicates = args.predicates_path.expanduser().resolve() if args.predicates_path else None
    if predicates is None and dataset in DATASETS:
        predicates = Path(DATASETS[dataset]["predicates"])
    overwrite = args.overwrite or None

    if build_demo:
        plan.steps.append(
            Step(
                "dataset",
                [
                    "meds-dev-dataset",
                    *hydra_overrides(
                        dataset=dataset,
                        demo=True,
                        output_dir=dataset_dir,
                        raw_input_dir=args.raw_input_dir.expanduser().resolve()
                        if args.raw_input_dir
                        else None,
                        do_overwrite=overwrite,
                    ),
                ],
                dataset_dir,
            )
        )

    if task:
        labels_dir = root / "labels" / safe_name(task)
        plan.steps.append(
            Step(
                "task",
                [
                    "meds-dev-task",
                    *hydra_overrides(
                        task=task,
                        dataset=dataset,
                        dataset_dir=dataset_dir,
                        dataset_predicates_path=args.predicates_path and predicates,
                        output_dir=labels_dir,
                        do_overwrite=overwrite,
                        allow_dataset_version_mismatch=getattr(args, "allow_dataset_version_mismatch", False)
                        or None,
                    ),
                ],
                labels_dir,
            )
        )

    if model:
        run_dir = root / "models" / safe_name(model)
        demo_model = build_demo if args.demo_model is None else args.demo_model
        plan.steps.append(
            Step(
                "model",
                [
                    "meds-dev-model",
                    *hydra_overrides(
                        model=model,
                        dataset_dir=dataset_dir,
                        dataset_name=dataset,
                        task_name=task,
                        labels_dir=labels_dir,
                        predicates_path=predicates,
                        output_dir=run_dir,
                        demo=demo_model,
                        do_overwrite=overwrite,
                        allow_dataset_version_mismatch=getattr(args, "allow_dataset_version_mismatch", False)
                        or None,
                    ),
                ],
                run_dir,
            )
        )
        eval_dir = root / "evaluation" / safe_name(model) / safe_name(task)
        plan.steps.append(
            Step(
                "evaluation",
                [
                    "meds-dev-evaluation",
                    *hydra_overrides(
                        predictions_dir=run_dir / dataset / task / "predict",
                        output_dir=eval_dir,
                        do_overwrite=overwrite,
                    ),
                ],
                eval_dir,
            )
        )
    return plan


def metric_lines(results: dict, prefix: str = "") -> list[str]:
    """The numeric entries of a results.json, flattened.

    Examples:
        >>> metric_lines({"samples_equally_weighted": {"roc_auc_score": 0.5, "n": 10}, "name": "x"})
        ['samples_equally_weighted/roc_auc_score: 0.5', 'samples_equally_weighted/n: 10']
    """
    out = []
    for k, v in results.items():
        if isinstance(v, dict):
            out.extend(metric_lines(v, f"{prefix}{k}/"))
        elif isinstance(v, int | float) and not isinstance(v, bool):
            out.append(f"{prefix}{k}: {v:.4g}" if isinstance(v, float) else f"{prefix}{k}: {v}")
    return out


def run(plan: Plan, dry_run: bool) -> int:
    what = " -> ".join(s.name for s in plan.steps)
    print(f"Dataset: {plan.dataset} ({'demo, built here' if plan.build_demo else plan.dataset_dir})")
    print(
        f"Task:    {plan.task or '-'}\nModel:   {plan.model or '-'}\nSteps:   {what}\nOutputs: {plan.root}\n"
    )

    for step in plan.steps:
        print(f"$ {shlex.join(step.cmd)}", flush=True)
        if dry_run:
            continue
        if shutil.which(step.cmd[0]) is None:
            print(
                f"{step.cmd[0]} not found; install MEDS-DEV (e.g. `uv sync`) and run this in its environment."
            )
            return 2
        start = time.monotonic()
        step.ok = subprocess.run(step.cmd).returncode == 0
        step.seconds = time.monotonic() - start
        print(f"--> {step.name}: {'OK' if step.ok else 'FAILED'} in {step.seconds:.0f}s\n", flush=True)
        if not step.ok:
            print(f"Logs of the failed step are in {step.output_dir / '.logs'}")
            break

    if dry_run:
        return 0

    print("Summary")
    for step in plan.steps:
        status = "not run" if step.ok is None else ("OK" if step.ok else "FAILED")
        took = f" ({step.seconds:.0f}s)" if step.seconds is not None else ""
        print(f"  {step.name:<11} {status}{took}")

    results_fp = (
        plan.root / "evaluation" / safe_name(plan.model or "") / safe_name(plan.task or "") / "results.json"
    )
    if plan.model and results_fp.is_file():
        print(f"\nEvaluation ({results_fp}):")
        for line in metric_lines(json.loads(results_fp.read_text())):
            print(f"  {line}")
    return 0 if all(s.ok for s in plan.steps) else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0],
        epilog=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--model", help=f"a registered model (default when nothing is given: {DEFAULT_MODEL})")
    p.add_argument("--task", help=f"a registered task (default with --model: {DEFAULT_TASK} if supported)")
    p.add_argument(
        "--dataset", help=f"a dataset name (default: {DEFAULT_DATASET}, or a demo the task supports)"
    )
    p.add_argument("--dataset_dir", type=Path, help="use this local MEDS dataset instead of building a demo")
    p.add_argument(
        "--predicates_path", type=Path, help="ACES predicates for a dataset that is not registered"
    )
    p.add_argument(
        "--allow_dataset_version_mismatch",
        action="store_true",
        help="run on a --dataset_dir built by another ETL version than the one MEDS-DEV pins for --dataset",
    )
    p.add_argument("--raw_input_dir", type=Path, help="keep or reuse the demo's raw download in this folder")
    p.add_argument("--work_dir", type=Path, default=Path("smoke_test"), help="where outputs go")
    p.add_argument(
        "--demo_model",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="run the model in its small demo mode (default: on for demo datasets, off for local ones)",
    )
    p.add_argument(
        "--overwrite", action="store_true", help="redo every step instead of reusing finished ones"
    )
    p.add_argument("--dry_run", action="store_true", help="only print the commands")
    args = p.parse_args(argv)
    if sys.version_info >= (3, 14):
        msg = "Warning: the MEDS-DEV tools crash on Python 3.14+ (hydra-core 1.3); use 3.11-3.13."
        print(msg, file=sys.stderr)
    return run(make_plan(args), args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
