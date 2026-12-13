import json
import logging
from pathlib import Path

import hydra
from omegaconf import DictConfig

from ..utils import run_in_env
from . import CFG_YAML
from .subset import EVALUATION_SUBSET_FILENAME, check_coverage, read_subset_block

logger = logging.getLogger(__name__)


@hydra.main(version_base=None, config_path=str(CFG_YAML.parent), config_name=CFG_YAML.stem)
def main(cfg: DictConfig):
    labels_dir, dataset_dir = cfg.get("labels_dir", None), cfg.get("dataset_dir", None)
    subset_fp = Path(cfg.output_dir) / EVALUATION_SUBSET_FILENAME
    subset_fp.unlink(missing_ok=True)  # from an earlier evaluation in the same output_dir
    if labels_dir or dataset_dir:
        if not (labels_dir and dataset_dir):
            raise ValueError("The coverage check needs both labels_dir and dataset_dir.")
        n = check_coverage(str(cfg.predictions_path), labels_dir, dataset_dir)
        logger.info(f"The predictions cover the {n} held-out prediction times of {labels_dir}.")
        block = read_subset_block(labels_dir)
        if block is not None:
            Path(cfg.output_dir).mkdir(parents=True, exist_ok=True)
            subset_fp.write_text(json.dumps(block, indent=2))
            logger.info(
                f"Evaluating on a test subset: {block['n_samples']} of {block['of_n_samples']} held-out "
                f"prediction times ({block['selection']})."
            )
    else:
        logger.warning(
            "labels_dir and dataset_dir are not set, so the predictions are not checked to cover the "
            "held-out split."
        )

    cmd_parts = [
        "meds-eval-cli",
        f'predictions_path="{cfg.predictions_path}"',
        f'output_file="{Path(cfg.output_dir) / "results.json"}"',
    ]
    cmd = " ".join(cmd_parts)

    logger.info(f"Running MEDS-Evaluation: {cmd}")

    run_in_env(
        cmd=cmd,
        output_dir=cfg.output_dir,
        do_overwrite=cfg.do_overwrite,
        run_as_script=False,
    )

    logger.info(f"Evaluation command {cmd} finished successfully.")


if __name__ == "__main__":  # pragma: no cover
    main()
