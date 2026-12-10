import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

import hydra
from omegaconf import DictConfig, OmegaConf

from ..models import MODELS, task_criteria_path
from ..tasks import TASKS
from . import PACK_YAML, VALIDATE_YAML, Result, max_size_kb
from .sections import (
    SCHEMA_VERSION,
    cohort_section,
    compute_section,
    coverage_matches,
    extras_section,
    model_definition_sha256,
    model_identity_section,
    outcome_disclosed,
    read_manifests,
    training_section,
    validate_draws,
    withhold_draws,
    withhold_threshold_metrics,
)

logger = logging.getLogger(__name__)


def build_result(
    *,
    dataset: str,
    task: str,
    model: str,
    evaluation_fp: Path | str,
    cohort_stats_fp: Path | str | None = None,
    model_output_dir: Path | str | None = None,
    split: str = "held_out",
    extras: list[str] | tuple[str, ...] = (),
    task_config_fp: Path | str | None = None,
    model_definition_dir: Path | str | None = None,
    version: str | None = None,
) -> Result:
    """Builds a version 2 result from an evaluation file and, optionally, cohort statistics and a model run.

    Args:
        dataset: The MEDS-DEV dataset name.
        task: The MEDS-DEV task name.
        model: The MEDS-DEV model name.
        evaluation_fp: The ``meds-eval`` output.
        cohort_stats_fp: A cohort statistics file from ``extract_ACES_cohort_stats`` for this dataset and
            task. When its evaluated split's outcome is suppressed, threshold metrics are withheld, since on a
            split of known size they give back the confusion matrix.
        model_output_dir: The ``output_dir`` given to ``meds-dev-model``. Only the steps behind this result
            are read: ``<dataset>/_shared/*`` and ``<dataset>/<task>/*`` (see `sections.step_dirs`).
        split: The split the predictions were made on.
        extras: Opt-in extras to publish (``top_features``). Empty by default.
        task_config_fp: The task's ACES YAML, checked against the cohort statistics. Defaults to the task
            registered in this MEDS-DEV install; give it when the model ran with another MEDS-DEV commit (a
            pinned packager scoring runs of other commits, as smstl does).
        model_definition_dir: The directory holding the model's ``model.yaml`` (and ``requirements.txt``) that
            the run used, hashed into ``model_identity.definition_sha256``. Defaults to the registered model.
        version: The result's ``version``. Defaults to this MEDS-DEV install's version.
    """
    eval_fp = Path(evaluation_fp)
    if not eval_fp.is_file():
        raise FileNotFoundError(f"File not found: {eval_fp}")

    evaluation = json.loads(eval_fp.read_text())
    timestamp = datetime.fromtimestamp(eval_fp.stat().st_mtime, tz=UTC)

    cohort = None
    if cohort_stats_fp is not None:
        stats = json.loads(Path(cohort_stats_fp).read_text())
        if task_config_fp is not None:
            task_yaml = Path(task_config_fp)
        else:
            task_yaml = task_criteria_path(task) if task in TASKS else None
        cohort = cohort_section(stats, task=task, split=split, task_yaml_fp=task_yaml)
        if outcome_disclosed(cohort) is False:
            evaluation, withheld = withhold_threshold_metrics(evaluation)
            if withheld:
                cohort["withheld_metrics"] = withheld
                logger.warning(
                    f"The cohort statistics suppress the {split!r} outcome, so these threshold metrics are "
                    f"withheld from the result: {withheld}."
                )
            evaluation, removed = withhold_draws(evaluation, "outcome_floor")
            if removed:
                logger.warning(
                    f"The cohort statistics suppress the {split!r} outcome, so draws are withheld."
                )
        matches = coverage_matches(evaluation, cohort)
        if matches is not None:
            cohort["coverage_matches_split"] = matches
            if not matches:
                evaluated, expected = evaluation["coverage"]["n_subjects"], cohort["split"]["n_subjects"]
                logger.warning(
                    f"The model was evaluated on about {evaluated} subjects, but the {split!r} split has "
                    f"about {expected}: its draws cannot be paired with those of models evaluated on the "
                    "whole split."
                )
    else:
        logger.warning(
            "No cohort_stats_fp given: the result has no cohort section, and its threshold metrics are not "
            "checked against the cohort's outcome floor. Run extract_ACES_cohort_stats on the task labels."
        )

    validate_draws(evaluation)

    model_identity = compute = training = extras_out = None
    manifests = read_manifests(model_output_dir, dataset, task) if model_output_dir is not None else {}
    if model_output_dir is not None and not manifests:
        logger.warning(f"No meds-algorithm manifests found under {model_output_dir}.")

    definition = None
    if model_definition_dir is not None:
        req = Path(model_definition_dir) / "requirements.txt"
        definition = model_definition_sha256(model_definition_dir, req if req.is_file() else None)
    elif model in MODELS:
        definition = model_definition_sha256(MODELS[model]["model_dir"], MODELS[model].get("requirements"))
    model_identity = model_identity_section(manifests, definition_sha256=definition) or None
    if manifests:
        compute = compute_section(manifests) or None
        training = training_section(manifests) or None
        extras_out = extras_section(manifests, include=extras) or None
    elif extras:
        raise ValueError("extras need model_output_dir, where the meds-algorithm manifests are.")

    version_kwargs = {"version": version} if version is not None else {}
    return Result(
        **version_kwargs,
        dataset=dataset,
        task=task,
        model=model,
        result=evaluation,
        timestamp=timestamp,
        schema_version=SCHEMA_VERSION,
        model_identity=model_identity,
        cohort=cohort,
        compute=compute,
        training=training,
        extras=extras_out,
    )


@hydra.main(version_base=None, config_path=str(PACK_YAML.parent), config_name=PACK_YAML.stem)
def pack_result(cfg: DictConfig):
    """Package the result of a MEDS-DEV experiment."""

    eval_fp = Path(cfg.evaluation_fp)
    if not eval_fp.is_file():
        raise FileNotFoundError(f"File not found: {eval_fp}")

    extras = cfg.get("extras", None) or []
    if not isinstance(extras, list | tuple):
        extras = OmegaConf.to_object(extras) if OmegaConf.is_config(extras) else [extras]

    result = build_result(
        dataset=cfg.dataset,
        task=cfg.task,
        model=cfg.model,
        evaluation_fp=eval_fp,
        cohort_stats_fp=cfg.get("cohort_stats_fp", None),
        model_output_dir=cfg.get("model_output_dir", None),
        split=cfg.get("split", "held_out"),
        extras=list(extras),
        task_config_fp=cfg.get("task_config_fp", None),
        model_definition_dir=cfg.get("model_definition_dir", None),
        version=cfg.get("version", None),
    )
    result.check_size()
    result.to_json(cfg.result_fp, do_overwrite=cfg.get("do_overwrite", False))


@hydra.main(
    version_base=None,
    config_path=str(VALIDATE_YAML.parent),
    config_name=VALIDATE_YAML.stem,
)
def validate_result(cfg: DictConfig):
    """Package the result of a MEDS-DEV experiment."""

    result_fp = Path(cfg.result_fp)

    if not result_fp.is_file():
        raise FileNotFoundError(f"File not found: {result_fp}")

    # File size check. A version 2 result carries more sections, so it gets a larger (but still small) cap: a
    # large file may mean row-level data slipped in.
    try:
        schema_version = json.loads(result_fp.read_text()).get("schema_version")
    except AttributeError:
        schema_version = None
    max_kb = max_size_kb(schema_version)
    size_kb = result_fp.stat().st_size / 1024
    if size_kb > max_kb:
        raise ValueError(f"Result file is too large ({size_kb:.2f} KB > {max_kb} KB)")

    try:
        Result.from_json(result_fp)
    except Exception as e:
        raise ValueError("Result should be packaged and decodable") from e


if __name__ == "__main__":  # pragma: no cover
    # This module hosts two entry points, so `python -m MEDS_DEV.results` takes the command name first, e.g.
    # `python -m MEDS_DEV.results validate result_fp=...`; the remaining arguments go to that command.
    commands = {"pack": pack_result, "validate": validate_result}
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        sys.exit(f"usage: python -m MEDS_DEV.results {{{','.join(commands)}}} [OVERRIDES...]")
    commands[sys.argv.pop(1)]()
