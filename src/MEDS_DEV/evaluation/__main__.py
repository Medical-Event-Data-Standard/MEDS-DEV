import logging
from pathlib import Path

import hydra
from omegaconf import DictConfig

from ..utils import run_in_env
from . import CFG_YAML

logger = logging.getLogger(__name__)


@hydra.main(version_base=None, config_path=str(CFG_YAML.parent), config_name=CFG_YAML.stem)
def main(cfg: DictConfig):
    cmd_parts = [
        "meds-eval-cli",
        f'predictions_path="{cfg.predictions_path}"',
        f'output_file="{Path(cfg.output_dir) / "results.json"}"',
    ]
    if cfg.get("bootstrap_n_resamples", None) is not None:
        n_resamples = int(cfg.bootstrap_n_resamples)
        n_draws = min(int(cfg.get("bootstrap_n_draws", None) or 0), n_resamples)
        cmd_parts += [f"bootstrap.n_resamples={n_resamples}", f"bootstrap.draws.n={n_draws}"]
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
