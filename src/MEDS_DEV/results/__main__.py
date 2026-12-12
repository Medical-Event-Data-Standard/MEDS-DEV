import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

import hydra
from omegaconf import DictConfig

from ..evaluation.subset import EVALUATION_SUBSET_FILENAME
from . import PACK_YAML, VALIDATE_YAML, Result

logger = logging.getLogger(__name__)

# A packaged result is about 0.6 KB of names and metrics. A full cohort block (see `cohort_stats.py`) adds
# at most about 0.5 KB, and an evaluation_subset block about 0.15 KB, so a result that carries both stays
# under the limit (about 1.25 KB).
MAX_SIZE_KB = 1.5


@hydra.main(version_base=None, config_path=str(PACK_YAML.parent), config_name=PACK_YAML.stem)
def pack_result(cfg: DictConfig):
    """Package the result of a MEDS-DEV experiment."""

    eval_fp = Path(cfg.evaluation_fp)
    if not eval_fp.is_file():
        raise FileNotFoundError(f"File not found: {eval_fp}")

    eval_result = json.loads(eval_fp.read_text())
    timestamp = datetime.fromtimestamp(eval_fp.stat().st_mtime, tz=UTC)

    # The cohort check is off unless both the labels and the dataset are given.
    labels_dir, dataset_dir = cfg.get("labels_dir"), cfg.get("dataset_dir")
    cohort_block = None
    if labels_dir or dataset_dir:
        if not (labels_dir and dataset_dir):
            raise ValueError("The cohort check needs both labels_dir and dataset_dir.")
        from .cohort_stats import cohort_block_for_result

        cohort_block = cohort_block_for_result(
            dataset=cfg.dataset,
            task=cfg.task,
            labels_dir=labels_dir,
            dataset_dir=dataset_dir,
            cohort_stats_dir=cfg.get("cohort_stats_dir"),
            dataset_version=cfg.get("dataset_version"),
        )

    # Written by meds-dev-evaluation next to its results.json when the predictions were for a test subset.
    subset_fp = eval_fp.parent / EVALUATION_SUBSET_FILENAME
    evaluation_subset = json.loads(subset_fp.read_text()) if subset_fp.is_file() else None
    if evaluation_subset is not None:
        logger.info(
            f"The result is on a test subset: {evaluation_subset['n_samples']} of "
            f"{evaluation_subset['of_n_samples']} held-out prediction times."
        )

    result = Result(
        dataset=cfg.dataset,
        task=cfg.task,
        model=cfg.model,
        result=eval_result,
        timestamp=timestamp,
        cohort_stats=cohort_block,
        evaluation_subset=evaluation_subset,
    )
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

    # File size check
    size_kb = result_fp.stat().st_size / 1024
    if size_kb > MAX_SIZE_KB:
        raise ValueError(f"Result file is too large ({size_kb:.2f} KB > {MAX_SIZE_KB} KB)")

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
