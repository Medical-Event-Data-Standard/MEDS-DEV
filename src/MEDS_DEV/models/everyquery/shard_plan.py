"""Choose EveryQuery's shard size from the dataset's shard sizes, and write the configuration every step reads.

EveryQuery's preprocessing (MEDS-Transforms stages) and pretraining's labelling hold one whole input shard in
memory, so memory grows with the number of measurements in the largest shard, not with the dataset. Datasets are
sharded by their ETL, and some ETLs write few, very large shards: on ALOTT (4 shards of up to 21M measurements)
preprocessing reached the 256 GB limit and aborted, while the same data re-sharded to 2,000 subjects per shard
finished at 169 GB.

So when the largest shard holds more than ``max_measurements_per_shard`` measurements, the configuration gains
``do_reshard: true`` and ``n_subjects_per_shard`` chosen so that a shard of average subjects holds about that
many measurements. Otherwise the configuration is copied unchanged, so a dataset whose shards are small enough
runs exactly as before. Only shard metadata is read: the Parquet footers' row counts and the ``subject_id``
column.

Usage: ``python shard_plan.py DATASET_DIR BASE_CONFIG OUT_CONFIG MAX_MEASUREMENTS_PER_SHARD``
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path


def shard_sizes(dataset_dir: Path) -> list[tuple[int, int]]:
    """``(measurements, subjects)`` of every data shard under ``dataset_dir/data``.

    >>> import tempfile, pyarrow as pa, pyarrow.parquet as pq
    >>> with tempfile.TemporaryDirectory() as d:
    ...     for split, ids in {"train": [1, 1, 2], "held_out": [3]}.items():
    ...         (Path(d) / "data" / split).mkdir(parents=True)
    ...         pq.write_table(pa.table({"subject_id": ids}), Path(d) / "data" / split / "0.parquet")
    ...     sorted(shard_sizes(Path(d)))
    [(1, 1), (3, 2)]
    """
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    sizes = []
    for shard in sorted((Path(dataset_dir) / "data").rglob("*.parquet")):
        if any(part.startswith(".") for part in shard.relative_to(dataset_dir).parts):
            continue
        rows = pq.ParquetFile(shard).metadata.num_rows
        subjects = pc.count_distinct(pq.read_table(shard, columns=["subject_id"])["subject_id"]).as_py()
        sizes.append((rows, subjects))
    return sizes


def plan(sizes: list[tuple[int, int]], max_measurements_per_shard: int) -> dict:
    """Whether to re-shard, and to how many subjects per shard.

    >>> plan([(21_000_000, 5_000), (10_000_000, 2_000)], 6_000_000)["n_subjects_per_shard"]
    1354
    >>> plan([(4_000_000, 10_000), (3_000_000, 9_000)], 6_000_000)["do_reshard"]
    False
    >>> plan([(9, 1)], 2)["n_subjects_per_shard"]  # never fewer than one subject per shard
    1
    >>> plan([], 10)["do_reshard"]
    False
    """
    measurements = sum(rows for rows, _ in sizes)
    subjects = sum(n for _, n in sizes)
    largest = max((rows for rows, _ in sizes), default=0)
    out = {
        "n_shards": len(sizes),
        "measurements": measurements,
        "subjects": subjects,
        "largest_shard_measurements": largest,
        "max_measurements_per_shard": max_measurements_per_shard,
        "do_reshard": largest > max_measurements_per_shard and subjects > 0,
    }
    if out["do_reshard"]:
        out["n_subjects_per_shard"] = max(1, math.floor(max_measurements_per_shard * subjects / measurements))
    return out


def write_config(base_config: Path, out_config: Path, decision: dict) -> None:
    """Copy ``base_config`` to ``out_config``, with the re-sharding settings appended when they are needed.

    >>> import tempfile
    >>> with tempfile.TemporaryDirectory() as d:
    ...     base, out = Path(d) / "base.yaml", Path(d) / "out.yaml"
    ...     _ = base.write_text("sampler:\\n  max_workers: 8\\n")
    ...     write_config(base, out, {"do_reshard": False})
    ...     unchanged = out.read_text() == base.read_text()
    ...     write_config(base, out, {"do_reshard": True, "n_subjects_per_shard": 1258})
    ...     print(unchanged); print(out.read_text().strip())
    True
    sampler:
      max_workers: 8
    # Added by shard_plan.py: the dataset's largest shard is too large for EveryQuery's memory.
    do_reshard: true
    n_subjects_per_shard: 1258
    """
    text = Path(base_config).read_text()
    if decision["do_reshard"]:
        if not text.endswith("\n"):
            text += "\n"
        text += (
            "# Added by shard_plan.py: the dataset's largest shard is too large for EveryQuery's memory.\n"
            f"do_reshard: true\nn_subjects_per_shard: {decision['n_subjects_per_shard']}\n"
        )
    Path(out_config).parent.mkdir(parents=True, exist_ok=True)
    Path(out_config).write_text(text)


def main(argv: list[str]) -> None:
    dataset_dir, base_config, out_config, budget = Path(argv[0]), Path(argv[1]), Path(argv[2]), int(argv[3])
    decision = plan(shard_sizes(dataset_dir), budget)
    write_config(base_config, out_config, decision)
    print(f"shard_plan: {json.dumps(decision)}", flush=True)


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1:])
