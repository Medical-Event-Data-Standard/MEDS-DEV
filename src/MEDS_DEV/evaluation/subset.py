"""Evaluation on a subset of the held-out split, and the check that predictions cover what they should.

Some models are too costly to run on every held-out prediction time (a generative model that samples many
futures per prediction time, for example). For those, MEDS-DEV can choose a subset of the held-out prediction
times and give the model only those:

- ``balanced``: ``n_positive`` positive and ``n_negative`` negative prediction times (e.g. 20 and 20).
- ``stratified``: ``n_samples`` prediction times at the held-out prevalence (the positives are
  ``round(n_samples * prevalence)``, drawn from the positives; the rest from the negatives).

When the held-out split cannot supply the subset (fewer positive or negative prediction times than a
``balanced`` subset asks for, or fewer prediction times than a ``stratified`` one), the subset would be
the whole split or most of it, so the run is on the whole held-out split instead: the model receives the
task's labels unchanged, and the result is an ordinary whole-split result (no ``evaluation_subset``).

The subset is drawn by MEDS-DEV from the labels, with a fixed seed, never by the model. The model receives a
copy of the task's labels in which the held-out split keeps only the chosen prediction times; the train and
tuning splits are unchanged. That copy also holds ``test_subset.json``, the aggregate counts recorded in the
packaged result (``evaluation_subset``): no subject IDs or times leave this directory.

The metrics of a subset are not those of the whole held-out split. Under ``balanced`` selection the
prevalence is 50%, so the average precision, calibration, accuracy and F1 change with it; the AUROC does not
depend on the prevalence, but with a few dozen prediction times its standard error is large (about 0.07 for
20 + 20). The result says so, so that subset results are shown apart from whole-split results.
"""

from __future__ import annotations

import json
import logging
import random
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import meds
import polars as pl

logger = logging.getLogger(__name__)

SUBJECT_ID = "subject_id"
PREDICTION_TIME = "prediction_time"
LABEL = "boolean_value"
KEYS = (SUBJECT_ID, PREDICTION_TIME)

SELECTIONS = ("balanced", "stratified")
#: The keys of a result's ``evaluation_subset`` block (aggregates only).
SUBSET_BLOCK_KEYS = ("selection", "seed", "n_samples", "n_positive", "of_n_samples", "of_n_positive")
#: The file, in the subset's label directory and next to the evaluation output, that holds the block.
SUBSET_BLOCK_FILENAME = "test_subset.json"
#: Written instead of SUBSET_BLOCK_FILENAME when the held-out split is too small for the subset, so that the
#: run is on the whole held-out split: its held-out totals (aggregate counts only).
WHOLE_SPLIT_FILENAME = "test_subset_whole_split.json"
EVALUATION_SUBSET_FILENAME = "evaluation_subset.json"


@dataclass(frozen=True)
class TestSubset:
    """How to choose the held-out subset.

    Examples:
        >>> TestSubset("balanced", n_positive=20, n_negative=20).name
        'balanced-20pos-20neg-seed0'
        >>> TestSubset("stratified", n_samples=1000, seed=3).name
        'stratified-1000-seed3'
        >>> TestSubset("balanced", n_positive=20)
        Traceback (most recent call last):
            ...
        ValueError: A balanced test subset needs n_positive and n_negative (positive integers), and no
        n_samples.
        >>> TestSubset("stratified", n_samples=100, n_positive=5)
        Traceback (most recent call last):
            ...
        ValueError: A stratified test subset needs n_samples (a positive integer), and no n_positive or
        n_negative.
        >>> TestSubset("random", n_samples=10)
        Traceback (most recent call last):
            ...
        ValueError: test_subset.selection must be one of ('balanced', 'stratified'), not 'random'.
    """

    __test__ = False  # not a pytest test class

    selection: str
    n_positive: int | None = None
    n_negative: int | None = None
    n_samples: int | None = None
    seed: int = 0

    def __post_init__(self):
        def positive_int(v: Any) -> bool:
            return isinstance(v, int) and not isinstance(v, bool) and v > 0

        if self.selection not in SELECTIONS:
            raise ValueError(f"test_subset.selection must be one of {SELECTIONS}, not {self.selection!r}.")
        if not isinstance(self.seed, int) or isinstance(self.seed, bool) or self.seed < 0:
            raise ValueError("test_subset.seed must be a non-negative integer.")
        if self.selection == "balanced":
            if not (positive_int(self.n_positive) and positive_int(self.n_negative)) or self.n_samples:
                raise ValueError(
                    "A balanced test subset needs n_positive and n_negative (positive integers), and no "
                    "n_samples."
                )
        elif not positive_int(self.n_samples) or self.n_positive or self.n_negative:
            raise ValueError(
                "A stratified test subset needs n_samples (a positive integer), and no n_positive or "
                "n_negative."
            )

    @classmethod
    def from_cfg(cls, cfg: Mapping[str, Any] | None) -> TestSubset | None:
        """The subset of a ``test_subset`` configuration, or None when ``selection`` is not set.

        Examples:
            >>> TestSubset.from_cfg(None)
            >>> TestSubset.from_cfg({"selection": None, "n_positive": 20})
            >>> TestSubset.from_cfg({"selection": "balanced", "n_positive": 20, "n_negative": 20,
            ...                      "seed": None})
            TestSubset(selection='balanced', n_positive=20, n_negative=20, n_samples=None, seed=0)
            >>> TestSubset.from_cfg({"selection": "stratified", "n_sample": 20})
            Traceback (most recent call last):
                ...
            ValueError: test_subset has unexpected keys ['n_sample']; allowed: selection, n_positive,
            n_negative, n_samples, seed.
        """
        if not cfg or cfg.get("selection") is None:
            return None
        allowed = ("selection", "n_positive", "n_negative", "n_samples", "seed")
        if unknown := sorted(set(cfg) - set(allowed)):
            raise ValueError(f"test_subset has unexpected keys {unknown}; allowed: {', '.join(allowed)}.")
        kwargs = {k: cfg.get(k) for k in allowed if cfg.get(k) is not None}
        return cls(**kwargs)

    @property
    def name(self) -> str:
        """A directory-safe name; runs on a subset are stored under ``<task>/subset.<name>/``."""
        if self.selection == "balanced":
            return f"balanced-{self.n_positive}pos-{self.n_negative}neg-seed{self.seed}"
        return f"stratified-{self.n_samples}-seed{self.seed}"


def _sample(n_rows: int, k: int, rng: random.Random) -> list[int]:
    return sorted(rng.sample(range(n_rows), k))


def shortfall(n_pos: int, n_neg: int, spec: TestSubset) -> str | None:
    """Why a held-out split of ``n_pos`` positive and ``n_neg`` negative prediction times is too small for
    the subset, or None if it is large enough.

    Examples:
        >>> print(shortfall(13, 25, TestSubset("balanced", n_positive=20, n_negative=20)))
        The balanced test subset asks for 20 positive and 20 negative prediction times, but the held-out
        split has 13 positive and 25 negative.
        >>> shortfall(20, 20, TestSubset("balanced", n_positive=20, n_negative=20)) is None
        True
        >>> print(shortfall(10, 20, TestSubset("stratified", n_samples=40)))
        The stratified test subset asks for 40 prediction times, but the held-out split has 30.
    """
    if spec.selection == "balanced":
        if spec.n_positive > n_pos or spec.n_negative > n_neg:
            return (
                f"The balanced test subset asks for {spec.n_positive} positive and {spec.n_negative} "
                f"negative prediction times, but the held-out split has {n_pos} positive and {n_neg} "
                "negative."
            )
    elif spec.n_samples > n_pos + n_neg:
        return (
            f"The stratified test subset asks for {spec.n_samples} prediction times, but the held-out split "
            f"has {n_pos + n_neg}."
        )
    return None


def select_subset(held_out: pl.DataFrame, spec: TestSubset) -> pl.DataFrame:
    """Chooses the held-out prediction times of a subset.

    Args:
        held_out: The held-out labels: ``subject_id``, ``prediction_time`` and ``boolean_value``, one row per
            prediction time.
        spec: How to choose them.

    Returns:
        The chosen rows, sorted by subject and time. The choice depends only on the rows (not on their order)
        and on the seed.

    Examples:
        >>> from datetime import datetime
        >>> labels = pl.DataFrame({
        ...     "subject_id": list(range(100)),
        ...     "prediction_time": [datetime(2020, 1, 1)] * 100,
        ...     "boolean_value": [i % 10 == 0 for i in range(100)],
        ... })
        >>> balanced = select_subset(labels, TestSubset("balanced", n_positive=5, n_negative=5))
        >>> balanced["boolean_value"].sum(), balanced.height
        (5, 10)
        >>> spec = TestSubset("balanced", n_positive=5, n_negative=5)
        >>> select_subset(labels.reverse(), spec).equals(balanced)
        True
        >>> select_subset(labels, TestSubset("balanced", n_positive=5, n_negative=5, seed=1)).equals(balanced)
        False
        >>> stratified = select_subset(labels, TestSubset("stratified", n_samples=40))
        >>> stratified["boolean_value"].sum(), stratified.height
        (4, 40)

        A subset larger than the labels allow fails:

        >>> select_subset(labels, TestSubset("balanced", n_positive=20, n_negative=20))
        Traceback (most recent call last):
            ...
        ValueError: The balanced test subset asks for 20 positive and 20 negative prediction times, but the
        held-out split has 10 positive and 90 negative.
        >>> select_subset(labels, TestSubset("stratified", n_samples=4))
        Traceback (most recent call last):
            ...
        ValueError: A stratified test subset of 4 prediction times at a prevalence of 0.1 would have 0
        positive and 4 negative ones (both must be at least 1 and available); change n_samples.
    """
    rows = held_out.select(*KEYS, LABEL).unique().sort(list(KEYS))
    if rows.select(KEYS).is_duplicated().any() or rows[LABEL].null_count():
        raise ValueError("Each held-out prediction time must have exactly one, non-null label.")
    positives = rows.filter(pl.col(LABEL))
    negatives = rows.filter(~pl.col(LABEL))
    n_pos, n_neg = positives.height, negatives.height

    if why := shortfall(n_pos, n_neg, spec):
        raise ValueError(why)
    if spec.selection == "balanced":
        want_pos, want_neg = spec.n_positive, spec.n_negative
    else:
        prevalence = n_pos / rows.height if rows.height else 0.0
        want_pos = round(spec.n_samples * prevalence)
        want_neg = spec.n_samples - want_pos
        if want_pos == 0 or want_neg == 0 or want_pos > n_pos or want_neg > n_neg:
            raise ValueError(
                f"A stratified test subset of {spec.n_samples} prediction times at a prevalence of "
                f"{prevalence:.3g} would have {want_pos} positive and {want_neg} negative ones (both must be "
                "at least 1 and available); change n_samples."
            )

    # One generator per class, so the positives drawn do not depend on the number of negatives.
    chosen_pos = positives[_sample(n_pos, want_pos, random.Random(f"{spec.seed}:positive"))]
    chosen_neg = negatives[_sample(n_neg, want_neg, random.Random(f"{spec.seed}:negative"))]
    return pl.concat([chosen_pos, chosen_neg]).sort(list(KEYS))


def subset_block(spec: TestSubset, held_out: pl.DataFrame, chosen: pl.DataFrame) -> dict[str, Any]:
    """The aggregate ``evaluation_subset`` block of a result (no subject IDs or times)."""
    held_out = held_out.select(*KEYS, LABEL).unique()
    return {
        "selection": spec.selection,
        "seed": spec.seed,
        "n_samples": chosen.height,
        "n_positive": int(chosen[LABEL].sum()),
        "of_n_samples": held_out.height,
        "of_n_positive": int(held_out[LABEL].sum()),
    }


def validate_subset_block(block: Any) -> dict[str, Any]:
    """Checks a result's ``evaluation_subset`` block. Raises ``ValueError`` if it is malformed.

    Examples:
        >>> block = {"selection": "balanced", "seed": 0, "n_samples": 40, "n_positive": 20,
        ...          "of_n_samples": 5123, "of_n_positive": 412}
        >>> validate_subset_block(block) == block
        True
        >>> validate_subset_block({**block, "subject_ids": [1, 2]})
        Traceback (most recent call last):
            ...
        ValueError: evaluation_subset has unexpected keys ['subject_ids']; allowed: selection, seed,
        n_samples, n_positive, of_n_samples, of_n_positive.
        >>> validate_subset_block({k: v for k, v in block.items() if k != "seed"})
        Traceback (most recent call last):
            ...
        ValueError: evaluation_subset is missing keys ['seed'].
        >>> validate_subset_block({**block, "selection": "first_40"})
        Traceback (most recent call last):
            ...
        ValueError: evaluation_subset.selection must be one of ('balanced', 'stratified').
        >>> validate_subset_block({**block, "n_samples": 6000})
        Traceback (most recent call last):
            ...
        ValueError: evaluation_subset counts are inconsistent: need n_positive <= n_samples,
        n_positive <= of_n_positive, n_samples - n_positive <= of_n_samples - of_n_positive and
        of_n_positive <= of_n_samples.
        >>> validate_subset_block({**block, "n_samples": 40.0})
        Traceback (most recent call last):
            ...
        ValueError: evaluation_subset.n_samples must be a non-negative integer.
    """
    if not isinstance(block, Mapping):
        raise ValueError("evaluation_subset must be a mapping.")
    if unknown := sorted(set(block) - set(SUBSET_BLOCK_KEYS)):
        raise ValueError(
            f"evaluation_subset has unexpected keys {unknown}; allowed: {', '.join(SUBSET_BLOCK_KEYS)}."
        )
    if missing := [k for k in SUBSET_BLOCK_KEYS if k not in block]:
        raise ValueError(f"evaluation_subset is missing keys {missing}.")
    if block["selection"] not in SELECTIONS:
        raise ValueError(f"evaluation_subset.selection must be one of {SELECTIONS}.")
    for key in SUBSET_BLOCK_KEYS[1:]:
        v = block[key]
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            raise ValueError(f"evaluation_subset.{key} must be a non-negative integer.")
    n, pos, of_n, of_pos = (block[k] for k in ("n_samples", "n_positive", "of_n_samples", "of_n_positive"))
    if not (pos <= n and pos <= of_pos and n - pos <= of_n - of_pos and of_pos <= of_n):
        raise ValueError(
            "evaluation_subset counts are inconsistent: need n_positive <= n_samples, "
            "n_positive <= of_n_positive, n_samples - n_positive <= of_n_samples - of_n_positive and "
            "of_n_positive <= of_n_samples."
        )
    return dict(block)


def _held_out_subjects(dataset_dir: Path | str) -> pl.DataFrame:
    splits_fp = Path(dataset_dir) / meds.subject_splits_filepath
    if not splits_fp.is_file():
        raise FileNotFoundError(f"{splits_fp} not found; the split of each subject is read from it.")
    return (
        pl.read_parquet(splits_fp, columns=[SUBJECT_ID, "split"])
        .filter(pl.col("split") == meds.held_out_split)
        .select(SUBJECT_ID)
        .unique()
    )


def _label_shards(labels_dir: Path | str) -> list[Path]:
    shards = sorted(Path(labels_dir).rglob("*.parquet"))
    if not shards:
        raise FileNotFoundError(f"No label shards (*.parquet) under {labels_dir}.")
    return shards


def _keys(df: pl.DataFrame) -> pl.DataFrame:
    return df.select(
        pl.col(SUBJECT_ID).cast(pl.Int64), pl.col(PREDICTION_TIME).cast(pl.Datetime("us"))
    ).unique()


def held_out_labels(labels_dir: Path | str, dataset_dir: Path | str) -> pl.DataFrame:
    """The labels of the held-out split (``subject_id``, ``prediction_time``, ``boolean_value``).

    The split of each subject is read from the dataset's ``metadata/subject_splits.parquet``, not from the
    shard names, so it does not depend on how the labels are sharded.
    """
    held_out = _held_out_subjects(dataset_dir)
    frames = [
        pl.read_parquet(fp, columns=[*KEYS, LABEL]).with_columns(
            pl.col(SUBJECT_ID).cast(pl.Int64), pl.col(PREDICTION_TIME).cast(pl.Datetime("us"))
        )
        for fp in _label_shards(labels_dir)
    ]
    return pl.concat(frames).join(held_out.with_columns(pl.col(SUBJECT_ID).cast(pl.Int64)), on=SUBJECT_ID)


def _write_whole_split(labels_dir: Path | str, out_dir: Path, of_n: int, of_pos: int, why: str) -> None:
    for fp in _label_shards(labels_dir):
        target = out_dir / fp.relative_to(labels_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(fp, target)
    (out_dir / SUBSET_BLOCK_FILENAME).unlink(missing_ok=True)
    (out_dir / WHOLE_SPLIT_FILENAME).write_text(
        json.dumps({"of_n_samples": of_n, "of_n_positive": of_pos}, indent=2)
    )
    logger.warning(
        f"{why} The run is on the whole held-out split ({of_n} prediction times, {of_pos} positive)."
    )
    return None


def write_subset_labels(
    labels_dir: Path | str, dataset_dir: Path | str, out_dir: Path | str, spec: TestSubset
) -> dict[str, Any] | None:
    """Writes the labels a model sees on a subset run, and returns the result block.

    When the held-out split is too small for the subset (see :func:`shortfall`), the labels are copied
    unchanged, so the run is on the whole held-out split: no block is written (the result is a whole-split
    result) and None is returned. ``out_dir/test_subset_whole_split.json`` then records the held-out totals.

    Every shard of ``labels_dir`` is copied to the same relative path under ``out_dir``, with the held-out
    prediction times outside the subset removed; the other splits are unchanged. The block is written to
    ``out_dir/test_subset.json``. A second call with the same inputs rewrites the same files.

    Examples:
        >>> import tempfile
        >>> from datetime import datetime
        >>> with tempfile.TemporaryDirectory() as d:
        ...     d = Path(d)
        ...     (d / "data/metadata").mkdir(parents=True)
        ...     pl.DataFrame({"subject_id": list(range(60)), "split": ["train"] * 20 + ["held_out"] * 40}
        ...                  ).write_parquet(d / "data/metadata/subject_splits.parquet")
        ...     for split, ids in (("train", range(20)), ("held_out", range(20, 60))):
        ...         (d / "labels" / split).mkdir(parents=True)
        ...         pl.DataFrame({"subject_id": list(ids),
        ...                       "prediction_time": [datetime(2020, 1, 1)] * len(ids),
        ...                       "boolean_value": [i % 4 == 0 for i in ids]}
        ...                      ).write_parquet(d / "labels" / split / "0.parquet")
        ...     block = write_subset_labels(d / "labels", d / "data", d / "subset",
        ...                                 TestSubset("balanced", n_positive=3, n_negative=4))
        ...     print(block)
        ...     print(pl.read_parquet(d / "subset/train/0.parquet").height,
        ...           pl.read_parquet(d / "subset/held_out/0.parquet").height,
        ...           json.loads((d / "subset/test_subset.json").read_text()) == block)
        {'selection': 'balanced', 'seed': 0, 'n_samples': 7, 'n_positive': 3, 'of_n_samples': 40,
         'of_n_positive': 10}
        20 7 True

        A held-out split too small for the subset is kept whole, and the run is on the whole split:

        >>> with tempfile.TemporaryDirectory() as d:
        ...     d = Path(d)
        ...     (d / "data/metadata").mkdir(parents=True)
        ...     pl.DataFrame({"subject_id": list(range(60)), "split": ["train"] * 20 + ["held_out"] * 40}
        ...                  ).write_parquet(d / "data/metadata/subject_splits.parquet")
        ...     for split, ids in (("train", range(20)), ("held_out", range(20, 60))):
        ...         (d / "labels" / split).mkdir(parents=True)
        ...         pl.DataFrame({"subject_id": list(ids),
        ...                       "prediction_time": [datetime(2020, 1, 1)] * len(ids),
        ...                       "boolean_value": [i % 4 == 0 for i in ids]}
        ...                      ).write_parquet(d / "labels" / split / "0.parquet")
        ...     print(write_subset_labels(d / "labels", d / "data", d / "subset",
        ...                               TestSubset("balanced", n_positive=20, n_negative=20)))
        ...     print(pl.read_parquet(d / "subset/held_out/0.parquet").height,
        ...           read_subset_block(d / "subset"),
        ...           json.loads((d / "subset/test_subset_whole_split.json").read_text()))
        None
        40 None {'of_n_samples': 40, 'of_n_positive': 10}
    """
    held_out_all = held_out_labels(labels_dir, dataset_dir)
    out_dir = Path(out_dir)
    totals = held_out_all.select(*KEYS, LABEL).unique()
    n_pos = int(totals[LABEL].sum())
    if why := shortfall(n_pos, totals.height - n_pos, spec):
        return _write_whole_split(labels_dir, out_dir, totals.height, n_pos, why)
    chosen = select_subset(held_out_all, spec)
    block = validate_subset_block(subset_block(spec, held_out_all, chosen))
    held_out_ids = held_out_all.select(SUBJECT_ID).unique()
    keep_keys = _keys(chosen).with_columns(pl.lit(True).alias("_keep"))

    for fp in _label_shards(labels_dir):
        shard = pl.read_parquet(fp)
        typed = shard.with_columns(
            pl.col(SUBJECT_ID).cast(pl.Int64).alias("_sid"),
            pl.col(PREDICTION_TIME).cast(pl.Datetime("us")).alias("_time"),
        )
        typed = typed.join(
            keep_keys.rename({SUBJECT_ID: "_sid", PREDICTION_TIME: "_time"}), on=["_sid", "_time"], how="left"
        ).join(
            held_out_ids.rename({SUBJECT_ID: "_sid"}).with_columns(pl.lit(True).alias("_held")),
            on="_sid",
            how="left",
        )
        kept = typed.filter(pl.col("_held").is_null() | pl.col("_keep").is_not_null()).select(shard.columns)
        target = out_dir / fp.relative_to(labels_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        kept.write_parquet(target)
    (out_dir / WHOLE_SPLIT_FILENAME).unlink(missing_ok=True)
    (out_dir / SUBSET_BLOCK_FILENAME).write_text(json.dumps(block, indent=2))
    logger.info(
        f"Test subset {spec.name}: {block['n_samples']} of {block['of_n_samples']} held-out prediction times "
        f"({block['n_positive']} positive)."
    )
    return block


def read_subset_block(labels_dir: Path | str) -> dict[str, Any] | None:
    """The block of a subset label directory, or None for the labels of a whole task."""
    fp = Path(labels_dir) / SUBSET_BLOCK_FILENAME
    return validate_subset_block(json.loads(fp.read_text())) if fp.is_file() else None


def check_coverage(predictions_path: str, labels_dir: Path | str, dataset_dir: Path | str) -> int:
    """Checks that the predictions cover exactly the held-out prediction times of ``labels_dir``.

    ``labels_dir`` is the task's label directory, or, for a subset run, the subset's label directory (whose
    held-out split holds only the subset). Returns the number of prediction times covered.

    Raises:
        ValueError: Some held-out prediction times have no prediction, or some predictions are for other
            prediction times, or a prediction time is predicted more than once. Only counts are reported.

    Examples:
        >>> import tempfile
        >>> from datetime import datetime
        >>> d = Path(tempfile.mkdtemp())
        >>> (d / "data/metadata").mkdir(parents=True)
        >>> pl.DataFrame({"subject_id": [1, 2, 3], "split": ["train", "held_out", "held_out"]}
        ...              ).write_parquet(d / "data/metadata/subject_splits.parquet")
        >>> (d / "labels").mkdir()
        >>> t = datetime(2020, 1, 1)
        >>> pl.DataFrame({"subject_id": [1, 2, 3], "prediction_time": [t] * 3,
        ...               "boolean_value": [True, False, True]}).write_parquet(d / "labels/0.parquet")
        >>> (d / "pred").mkdir()
        >>> def predict(ids):
        ...     pl.DataFrame({"subject_id": ids, "prediction_time": [t] * len(ids)}
        ...                  ).write_parquet(d / "pred/0.parquet")
        >>> predict([2, 3])
        >>> check_coverage(str(d / "pred/**/*.parquet"), d / "labels", d / "data")
        2
        >>> predict([2])
        >>> check_coverage(str(d / "pred/**/*.parquet"), d / "labels", d / "data")
        Traceback (most recent call last):
            ...
        ValueError: The predictions do not cover the held-out prediction times of .../labels: 1 of 2 have no
        prediction, 0 predictions are for other prediction times and 0 prediction times are predicted more
        than once. Evaluate on a subset with test_subset (meds-dev-model) instead of predicting part of the
        held-out split.
        >>> import shutil; shutil.rmtree(d)
    """
    labels = held_out_labels(labels_dir, dataset_dir).select(KEYS)
    expected = _keys(labels)
    predictions = pl.read_parquet(predictions_path, columns=list(KEYS))
    typed = predictions.select(
        pl.col(SUBJECT_ID).cast(pl.Int64), pl.col(PREDICTION_TIME).cast(pl.Datetime("us"))
    )
    got = typed.unique()
    # A prediction time that appears twice in the labels may appear twice in the predictions.
    duplicated = (typed.height - got.height) - (labels.height - expected.height)
    missing = expected.join(got, on=list(KEYS), how="anti").height
    extra = got.join(expected, on=list(KEYS), how="anti").height
    if missing or extra or duplicated:
        raise ValueError(
            f"The predictions do not cover the held-out prediction times of {labels_dir}: {missing} of "
            f"{expected.height} have no prediction, {extra} predictions are for other prediction times and "
            f"{duplicated} prediction times are predicted more than once. Evaluate on a subset with "
            "test_subset (meds-dev-model) instead of predicting part of the held-out split."
        )
    return expected.height
