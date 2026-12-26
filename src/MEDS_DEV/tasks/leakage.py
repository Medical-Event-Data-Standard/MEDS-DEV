"""A static leakage lint for MEDS-DEV task configurations (``meds-dev-lint-tasks``).

The generic half, :mod:`MEDS_DEV.tasks.timing`, places every window and predicate read of an ACES task on one
time axis relative to the prediction time. This module is MEDS-DEV's policy on top of it: the rules, the
per-task exceptions and the command-line entry point. It needs no data. A task is linted once per supported
dataset, with that dataset's ``predicates.yaml`` (which overrides the task's predicates of the same name),
so dataset-specific definitions (``within``/``during`` rules, code lists) are checked too; a task with no
supported dataset is linted with placeholder codes for its ``???`` predicates.

Rules (stable ids; see :data:`RULES`):

- ``L0`` (error): the configuration cannot be loaded by the installed ACES (e.g. it uses ``within``/``during``
  with es-aces 0.8.2), so it was not checked.
- ``L1`` (error): the label can be settled positive by data strictly before the prediction time.
- ``L2`` (error): the label can be settled positive by an event at the prediction timestamp itself.
- ``L3`` (warning): the label also reads data from before the prediction time (e.g. a look-back ``within``
  with ``max: 0``, or a ``during`` state opened earlier), so part of it is visible in the input.
- ``L4``: the cohort is chosen using data after the prediction time. Often deliberate; four sub-kinds:

  - ``L4.gap`` (info): an outcome blackout right after the prediction time: a window starting at or before
    it, of bounded length, whose ``has`` constraint excludes (``max`` 0) only predicates the label reads.
    This is the MEDS-DEV gap convention (e.g. no death in ``(0, +1d]`` for a mortality task), so it needs
    no declaration.
  - ``L4.censor`` (warning): follow-up or censoring: a constraint or window bound that needs later data to
    exist (``_RECORD_END``, ``_ANY_EVENT``), or excludes a later death or discharge, or a window that needs
    a later death or discharge event.
  - ``L4.trigger`` (warning): the trigger lies after the prediction time, or its predicate reads after it,
    so the samples are chosen by later data.
  - ``L4.constraint`` (warning): any other ``has`` constraint or window bound reading after the prediction
    time (e.g. a required measurement in the label window).
- ``L5`` (error; info when the codes are only shared): the label is trivially positive because the trigger
  event itself satisfies the label predicate inside the label window.
- ``L6`` (error): the prediction time is missing, or is placed by an event or record end after it, or by an
  event whose predicate reads after it.

A task declares deliberate findings in its metadata, by rule or by family (``L4``: every sub-kind); a declared
finding is reported at ``info``::

    metadata:
      leakage_exceptions:
        - rule: L4.censor
          reason: Patients who die within a day of the CTPA are excluded, as in INSPECT.

Birth (``MEDS_BIRTH``), static (patient demographic) and ``_RECORD_START`` reads are known at the prediction
time; L3 and L4 ignore them.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import multiprocessing
import re
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml
from aces.config import PlainPredicateConfig, TaskExtractorConfig
from aces.types import ANY_EVENT_COLUMN, END_OF_RECORD_KEY, START_OF_RECORD_KEY

from . import LEAKAGE_RULE_FAMILIES, LEAKAGE_RULE_IDS
from .timing import (
    INF,
    PLAIN,
    STATIC,
    Bound,
    Read,
    TimeRange,
    WithinPredicateConfig,
    format_offset,
    task_timing,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .timing import TaskTiming

try:  # Python 3.11+
    from re import _constants as _sre_c
    from re import _parser as _sre_p
except ImportError:  # pragma: no cover
    import sre_constants as _sre_c
    import sre_parse as _sre_p

ERROR, WARNING, INFO = "error", "warning", "info"
SEVERITY_ORDER = {INFO: 0, WARNING: 1, ERROR: 2}


@dataclasses.dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    title: str


RULES = {
    "L0": Rule("L0", ERROR, "Task config cannot be analysed"),
    "L1": Rule("L1", ERROR, "Label at or before prediction time"),
    "L2": Rule("L2", ERROR, "Same-timestamp label"),
    "L3": Rule("L3", WARNING, "Label decided by input history"),
    "L4.gap": Rule("L4.gap", INFO, "Outcome blackout after the prediction time (gap convention)"),
    "L4.censor": Rule("L4.censor", WARNING, "Cohort censored by follow-up, record end, death or discharge"),
    "L4.trigger": Rule("L4.trigger", WARNING, "Trigger chosen using the future"),
    "L4.constraint": Rule("L4.constraint", WARNING, "Cohort constraint reading the future"),
    "L5": Rule("L5", ERROR, "Trivial label"),
    "L6": Rule("L6", ERROR, "Prediction time"),
}
assert tuple(RULES) == LEAKAGE_RULE_IDS
assert all(any(r.startswith(f"{fam}.") for r in RULES) for fam in LEAKAGE_RULE_FAMILIES)


def family(rule: str) -> str:
    """The family of a rule id (``"L4.gap"`` -> ``"L4"``)."""
    return rule.split(".")[0]


@dataclasses.dataclass
class Finding:
    """One finding of the lint for a task (merged over the datasets it holds for)."""

    rule: str
    severity: str
    message: str
    datasets: list[str] = dataclasses.field(default_factory=list)
    declared: bool = False
    reason: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


def _fmt(r: TimeRange) -> str:
    return str(r)


def _is_birth(cfg: TaskExtractorConfig, name: str) -> bool:
    p = cfg.predicates.get(name)
    if not isinstance(p, PlainPredicateConfig):
        return False
    code = p.code.get("regex", "") if isinstance(p.code, dict) else str(p.code)
    return "MEDS_BIRTH" in str(code)


def _known_at_prediction(cfg: TaskExtractorConfig, r: Read) -> bool:
    return r.kind in (STATIC, START_OF_RECORD_KEY) or _is_birth(cfg, r.predicate)


_ENDS_OBSERVATION = re.compile(r"death|dead|died|deceased|discharge|stay_end|end_of_stay", re.IGNORECASE)


def _ends_observation(predicates: dict[str, Any], name: str) -> bool:
    """Whether a predicate is a death or a discharge (by its name, or a ``MEDS_DEATH`` code), or the record
    end.

    Examples:
        >>> preds = {"x": PlainPredicateConfig({"regex": "^MEDS_DEATH.*"}), "y": PlainPredicateConfig("Y")}
        >>> [_ends_observation(preds, n) for n in ("x", "y", "icu_discharge", "_RECORD_END")]
        [True, False, True, True]
    """
    if name == END_OF_RECORD_KEY or _ENDS_OBSERVATION.search(name):
        return True
    p = predicates.get(name)
    return isinstance(p, PlainPredicateConfig) and "MEDS_DEATH" in str(p.code)


def _union(reads: list[Read]) -> TimeRange:
    out = reads[0].offset
    for r in reads[1:]:
        out = out.union(r.offset)
    return out


def _by_leaf(reads: list[Read]) -> dict[str, list[Read]]:
    out = defaultdict(list)
    for r in reads:
        out[r.predicate].append(r)
    return dict(out)


def _describe_reads(reads: list[Read]) -> str:
    parts = []
    for leaf, rs in sorted(_by_leaf(reads).items()):
        via = sorted({v for r in rs for v in r.via})
        parts.append(f"`{leaf}` {_fmt(_union(rs))}" + (f" (via {', '.join(via)})" if via else ""))
    return "; ".join(parts)


def _constraint(c: Any) -> str:
    if isinstance(c, tuple):
        return f"({c[0]}, {c[1]})"
    return str(c)


# ---------------------------------------------------------------------------------------------------------
# Code sets, for L5
# ---------------------------------------------------------------------------------------------------------

_BEGIN, _END = "\x02", "\x03"


class _NotFiniteError(Exception):
    pass


def _expand(parsed: Any, limit: int, minimal: bool) -> list[str]:
    out = [""]
    for op, av in parsed:
        if op is _sre_c.LITERAL:
            alts = [chr(av)]
        elif op is _sre_c.IN:
            chars = []
            for iop, iav in av:
                if iop is _sre_c.LITERAL:
                    chars.append(chr(iav))
                elif iop is _sre_c.RANGE and iav[1] - iav[0] < 64:
                    chars.extend(chr(c) for c in range(iav[0], iav[1] + 1))
                else:
                    raise _NotFiniteError
            alts = chars[:1] if minimal else chars
        elif op is _sre_c.BRANCH:
            alts = [s for sub in av[1] for s in _expand(sub, limit, minimal)]
        elif op is _sre_c.SUBPATTERN:
            alts = _expand(av[-1], limit, minimal)
        elif op in (_sre_c.MAX_REPEAT, _sre_c.MIN_REPEAT):
            lo, hi, sub = av
            if minimal:
                counts = [lo]
            elif hi is _sre_c.MAXREPEAT or hi > 4:
                raise _NotFiniteError
            else:
                counts = range(lo, hi + 1)
            inner = _expand(sub, limit, minimal) if any(counts) else [""]
            alts = []
            for n in counts:
                seqs = [""]
                for _ in range(n):
                    seqs = [a + b for a in seqs for b in inner]
                alts.extend(seqs)
        elif op is _sre_c.AT and av in (_sre_c.AT_BEGINNING, _sre_c.AT_BEGINNING_STRING):
            alts = [_BEGIN]
        elif op is _sre_c.AT and av in (_sre_c.AT_END, _sre_c.AT_END_STRING):
            alts = [_END]
        elif minimal and op is _sre_c.ANY:
            alts = ["X"]
        else:
            raise _NotFiniteError
        out = [a + b for a in out for b in alts]
        if len(out) > limit:
            raise _NotFiniteError
    return out


def regex_language(pattern: str, limit: int = 50000) -> set[str] | None:
    """The finite set of codes a fully anchored regex matches (search semantics), or ``None``.

    Examples:
        >>> sorted(regex_language("^(?:ICD10//(?:I21|I22)(?://start)?$)"))
        ['ICD10//I21', 'ICD10//I21//start', 'ICD10//I22', 'ICD10//I22//start']
        >>> regex_language("MEDS_DEATH.*") is None, regex_language("^ICD10//I21") is None
        (True, True)
    """
    try:
        strings = _expand(_sre_p.parse(pattern), limit, minimal=False)
    except (_NotFiniteError, re.error, RecursionError):
        return None
    out = set()
    for s in strings:
        if not (s.startswith(_BEGIN) and s.endswith(_END)):
            return None  # unanchored: under search semantics, every extension matches too
        core = s[1:-1]
        if _BEGIN in core or _END in core:
            continue  # an anchor in the middle: matches nothing
        out.add(core)
    return out


def _witnesses(pattern: str, limit: int = 50000) -> set[str]:
    """Some codes ``pattern`` matches (its finite language, or one short code per alternative)."""
    try:
        strings = _expand(_sre_p.parse(pattern), limit, minimal=True)
    except (_NotFiniteError, re.error, RecursionError):
        return set()
    out = {s.replace(_BEGIN, "").replace(_END, "") for s in strings}
    return {s for s in out if re.search(pattern, s)}


def _code_matches(spec: Any, code: str) -> bool:
    if isinstance(spec, dict):
        if "regex" in spec:
            return re.search(spec["regex"], code) is not None
        if "any" in spec:
            return code in spec["any"]
        return False
    return code == spec


def _language(spec: Any) -> set[str] | None:
    if isinstance(spec, dict):
        if "regex" in spec:
            return regex_language(spec["regex"])
        if "any" in spec:
            return set(spec["any"])
        return None
    return {spec}


def _filters(p: PlainPredicateConfig) -> tuple:
    return (
        p.value_min,
        p.value_max,
        p.value_min_inclusive,
        p.value_max_inclusive,
        tuple(sorted((p.other_cols or {}).items(), key=str)),
        getattr(p, "where", None),
    )


_NO_FILTERS = (None, None, None, None, (), None)


def implies(t: PlainPredicateConfig, label: PlainPredicateConfig) -> bool:
    """Whether every event matching ``t`` also matches ``label``.

    Examples:
        >>> implies(PlainPredicateConfig("A"), PlainPredicateConfig({"regex": "^(?:A|B)$"}))
        True
        >>> implies(PlainPredicateConfig({"regex": "^(?:A|B)$"}), PlainPredicateConfig("A"))
        False
        >>> implies(PlainPredicateConfig("A"), PlainPredicateConfig("A", value_min=2))
        False
    """
    lf = _filters(label)
    if lf != _NO_FILTERS and lf != _filters(t):
        return False
    if t.code == label.code:
        return True
    lang = _language(t.code)
    return lang is not None and all(_code_matches(label.code, c) for c in lang)


def shares_codes(a: PlainPredicateConfig, b: PlainPredicateConfig) -> bool:
    """Whether some code matches both predicates (checked on example codes; may miss overlaps).

    Examples:
        >>> shares_codes(PlainPredicateConfig({"regex": "^ICD10//I2.*"}), PlainPredicateConfig("ICD10//I21"))
        True
        >>> shares_codes(PlainPredicateConfig("A"), PlainPredicateConfig("B"))
        False
    """
    if a.code == b.code:
        return True
    for x, y in ((a, b), (b, a)):
        lang = _language(x.code)
        if lang is None and isinstance(x.code, dict) and "regex" in x.code:
            lang = _witnesses(x.code["regex"])
        if lang and any(_code_matches(y.code, c) for c in lang):
            return True
    return False


# ---------------------------------------------------------------------------------------------------------
# The rules
# ---------------------------------------------------------------------------------------------------------


def _before(r: TimeRange) -> TimeRange:
    """The part of ``r`` strictly before the prediction time (``r`` must reach before it)."""
    return r if r.hi.at < 0 else TimeRange(r.lo, Bound(0.0, False))


def _covered(r: TimeRange, ranges: list[TimeRange]) -> bool:
    return any(e.covers(r) for e in ranges)


def _cohort_exclusions(cfg: TaskExtractorConfig, t: TaskTiming) -> dict[str, list[TimeRange]]:
    """When the cohort guarantees each plain predicate absent (relative to the prediction time): windows with
    ``has: {p: (None, 0)}``, where ``p`` is the predicate or an ``or`` of it.

    A label read of such a predicate in that range can never be positive, so it carries no input history.
    """
    out: dict[str, list[TimeRange]] = defaultdict(list)
    for w, wcfg in cfg.windows.items():
        for pred, constraint in (wcfg.has or {}).items():
            if not (isinstance(constraint, tuple) and constraint[1] == 0):
                continue
            terms = t.predicates.evidence_terms(pred) if pred in cfg.predicates else None
            for term in terms or []:
                if len(term) == 1 and (lit := next(iter(term))).kind == PLAIN:
                    out[lit.predicate].append(lit.offset + t.windows[w].span)
    return out


def lint_config(cfg: TaskExtractorConfig) -> list[Finding]:
    """Applies rules L1-L6 to one loaded task configuration.

    Examples:
        >>> from aces.config import EventConfig, WindowConfig
        >>> cfg = TaskExtractorConfig(
        ...     predicates={"adm": PlainPredicateConfig("ADM"), "death": PlainPredicateConfig("DEATH")},
        ...     trigger=EventConfig("adm"),
        ...     windows={
        ...         "input": WindowConfig(None, "trigger + 24h", True, True, index_timestamp="end"),
        ...         "target": WindowConfig("trigger", "start + 30d", True, True, label="death"),
        ...     },
        ... )
        >>> [(f.rule, f.severity) for f in lint_config(cfg)]
        [('L1', 'error')]
    """
    t = task_timing(cfg)
    findings: list[Finding] = []

    def add(rule: str, message: str, severity: str | None = None) -> None:
        findings.append(Finding(rule, severity or RULES[rule].severity, message))

    # L6: the prediction time.
    if t.index_point is None:
        add(
            "L6",
            "no window sets `index_timestamp`; the prediction time is undefined (times are from the trigger)",
        )
    else:
        for point, step in t.path(t.index_point):
            if step.kind not in ("event", "record_end"):
                continue
            w, side = point.split(".")
            where = t.offset(point)
            reads = [r for r in t.bound_reads.get((w, side), []) if not _known_at_prediction(cfg, r)]
            late = [r for r in reads if r.offset.reaches_after(0)]
            if step.kind == "record_end" or where.reaches_after(0):
                what = "end of the record" if step.kind == "record_end" else f"next `{step.predicate}` event"
                add(
                    "L6",
                    f"the prediction time `{t.index_point}` is placed from `{point}`, the {what}, which lies "
                    f"{_fmt(where)} from it",
                )
            elif late:
                add(
                    "L6",
                    f"the prediction time `{t.index_point}` is placed by `{step.predicate}` events "
                    f"(`{point}`), whose predicate reads after the prediction time: {_describe_reads(late)}",
                )

    # L1/L2/L3: the label.
    if t.label_window:
        lw, lp = t.label_window, t.label_predicate
        rows = t.windows[lw].span
        decided = t.label_decided
        early = [
            r
            for r in t.label_reads
            if not r.bounded and r.kind != STATIC and (r.offset.reaches_before(0) or r.offset.includes(0))
        ]
        if decided.reaches_before(0):
            add(
                "L1",
                f"label `{lp}` (window `{lw}`, events {_fmt(rows)}) can be settled positive from "
                f"{format_offset(decided.lo.at)} relative to the prediction time; it reads "
                f"{_describe_reads(early) or 'static data'}",
            )
        elif decided.lo.at == 0 and decided.lo.inclusive:
            add(
                "L2",
                f"label `{lp}` (window `{lw}`, events {_fmt(rows)}) can be settled positive by an event at "
                f"the prediction timestamp: {_describe_reads([r for r in early if r.offset.includes(0)])}",
            )
        if not decided.reaches_before(0):
            excluded = _cohort_exclusions(cfg, t)
            past = [
                r
                for r in t.label_reads
                if r.offset.reaches_before(0)
                and not _known_at_prediction(cfg, r)
                and not _covered(_before(r.offset), excluded.get(r.predicate, []))
            ]
            if past:
                add(
                    "L3",
                    f"label `{lp}` (window `{lw}`) reads data from before the prediction time: "
                    f"{_describe_reads(past)}",
                )

    # L4: the cohort, by sub-kind (gap convention, censoring, trigger, other constraints).
    label_leaves = {r.predicate for r in t.label_reads if r.kind == PLAIN}
    for w, by_pred in t.constraint_reads.items():
        span = t.windows[w].span
        for pred, reads in by_pred.items():
            reads = [r for r in reads if not _known_at_prediction(cfg, r)]
            late = [r for r in reads if r.offset.reaches_after(0)]
            if not late:
                continue
            constraint = cfg.windows[w].has[pred]
            absence = isinstance(constraint, tuple) and constraint[1] == 0 and constraint[0] in (None, 0)
            if (
                absence
                and w != t.label_window
                and span.lo.at <= 0 < span.hi.at < INF
                and all(r.kind == PLAIN and r.predicate in label_leaves for r in reads)
            ):
                rule, note = "L4.gap", "; an outcome blackout (the label's own predicates are excluded)"
            elif any(r.kind in (END_OF_RECORD_KEY, ANY_EVENT_COLUMN) for r in late) or (
                absence
                and all(r.kind == PLAIN and _ends_observation(cfg.predicates, r.predicate) for r in late)
            ):
                rule, note = "L4.censor", ""
            else:
                rule, note = "L4.constraint", ""
            whole = _union(late)
            end = " (to the end of the record)" if whole.hi.at == INF else ""
            add(
                rule,
                f"window `{w}` constraint `{pred}: {_constraint(constraint)}` reads "
                f"{_fmt(whole)}{end} relative to the prediction time: {_describe_reads(late)}{note}",
            )
    trigger_late = [
        r for r in t.trigger_reads if not _known_at_prediction(cfg, r) and r.offset.reaches_after(0)
    ]
    if t.index_point and t.trigger.reaches_after(0):
        add(
            "L4.trigger",
            f"the trigger `{cfg.trigger.predicate}` lies {_fmt(t.trigger)} from the prediction time: samples "
            f"are chosen by a later event; it reads {_describe_reads(trigger_late)}",
        )
    elif trigger_late:
        add(
            "L4.trigger",
            f"the trigger `{cfg.trigger.predicate}` reads after the prediction time: "
            f"{_describe_reads(trigger_late)}",
        )
    index_path = {p for p, _ in t.path(t.index_point)} if t.index_point else set()
    for w, side in t.bound_reads:
        wt = t.windows[w]
        if w == t.label_window and side != wt.root:
            continue  # the label window's closing event sets the label horizon
        if f"{w}.{side}" in index_path:
            continue  # reported by L6
        where = wt.start if side == "start" else wt.end
        if where.reaches_after(0):
            bound = wt.steps[side].predicate
            reads = [r for r in t.bound_reads[(w, side)] if not _known_at_prediction(cfg, r)]
            censor = all(
                r.kind in (END_OF_RECORD_KEY, ANY_EVENT_COLUMN)
                or _ends_observation(cfg.predicates, r.predicate)
                for r in reads
            )
            add(
                "L4.censor" if censor else "L4.constraint",
                f"window `{w}` {side} is the {'previous' if where.lo.at == -INF else 'next'} "
                f"`{bound}` event, {_fmt(where)} from the prediction time: samples without one are dropped",
            )

    return findings


def lint_trivial_label(cfg: TaskExtractorConfig, t: TaskTiming | None = None) -> list[Finding]:
    """Rule L5: whether the trigger event itself makes the label positive.

    Examples:
        >>> from aces.config import EventConfig, WindowConfig
        >>> cfg = TaskExtractorConfig(
        ...     predicates={"mi": PlainPredicateConfig("MI")},
        ...     trigger=EventConfig("mi"),
        ...     windows={
        ...         "input": WindowConfig(None, "trigger", True, True, index_timestamp="end"),
        ...         "target": WindowConfig("trigger", "start + 30d", True, True, label="mi"),
        ...     },
        ... )
        >>> [(f.rule, f.severity) for f in lint_trivial_label(cfg)]
        [('L5', 'error')]
    """
    t = t or task_timing(cfg)
    if not t.label_window or getattr(cfg.trigger, "every", None) or cfg.trigger.predicate.startswith("_"):
        return []
    trig_terms = t.predicates.evidence_terms(cfg.trigger.predicate)
    label_terms = t.predicates.evidence_terms(t.label_predicate)
    if trig_terms is None or label_terms is None:
        return []
    trig_terms = [
        {lit.predicate for lit in term if lit.kind == PLAIN and lit.offset.includes(0)} for term in trig_terms
    ]
    lw = t.label_window
    w = cfg.windows[lw]
    start, end = t.offset(f"{lw}.start", "trigger"), t.offset(f"{lw}.end", "trigger")
    rows = TimeRange(
        dataclasses.replace(start.lo, inclusive=start.lo.inclusive and w.start_inclusive),
        dataclasses.replace(end.hi, inclusive=end.hi.inclusive and w.end_inclusive),
    )

    def implied(name: str) -> bool:
        return all(
            any(implies(cfg.predicates[tp], cfg.predicates[name]) for tp in term)
            for term in trig_terms
            if term
        ) and all(trig_terms)

    for term in label_terms:
        if term and all(
            lit.kind == PLAIN and (lit.offset + rows).includes(0) and implied(lit.predicate) for lit in term
        ):
            names = ", ".join(sorted(f"`{lit.predicate}`" for lit in term))
            return [
                Finding(
                    "L5",
                    ERROR,
                    f"the trigger event `{cfg.trigger.predicate}` satisfies the label `{t.label_predicate}` "
                    f"({names}) inside the label window `{lw}` (events {_fmt(rows)} from the trigger)",
                )
            ]
    label_plain = {lit.predicate for term in label_terms for lit in term if lit.kind == PLAIN}
    trig_plain = {p for term in trig_terms for p in term}
    shared = sorted(
        (lp, tp)
        for lp in label_plain
        for tp in trig_plain
        if shares_codes(cfg.predicates[lp], cfg.predicates[tp])
    )
    if shared:
        pairs = ", ".join(f"`{lp}`~`{tp}`" for lp, tp in shared[:5])
        why = (
            "contains the trigger event, but the label needs more than the trigger event (a value range, "
            "another code or a later event)"
            if rows.includes(0)
            else "excludes the trigger event"
        )
        return [
            Finding(
                "L5",
                INFO,
                f"the label shares codes with the trigger ({pairs}); the label window `{lw}` (events "
                f"{_fmt(rows)} from the trigger) {why}",
            )
        ]
    return []


# ---------------------------------------------------------------------------------------------------------
# Tasks, datasets and exceptions
# ---------------------------------------------------------------------------------------------------------


@dataclasses.dataclass
class TaskReport:
    task: str
    datasets: list[str]
    findings: list[Finding]

    def worst(self, include_declared: bool = False) -> str | None:
        sev = [f.severity for f in self.findings if include_declared or not f.declared]
        return max(sev, key=SEVERITY_ORDER.get) if sev else None

    def as_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "datasets": self.datasets,
            "findings": [f.as_dict() for f in self.findings],
        }


def _placeholder_predicates(task_fp: Path, tmp: Path) -> Path:
    raw = yaml.safe_load(task_fp.read_text()) or {}
    placeholders = {
        name: {"code": f"{name}"} for name, spec in (raw.get("predicates") or {}).items() if spec == "???"
    }
    out = tmp / "placeholder_predicates.yaml"
    out.write_text(yaml.safe_dump({"predicates": placeholders}))
    return out


def _first_line(e: Exception) -> str:
    text = f"{type(e).__name__}: {e}".strip().splitlines()[0]
    return text if len(text) <= 300 else text[:297] + "..."


_EXTENSION_KEYS = re.compile(r"^\s+(within|during|where):", re.MULTILINE)


def _load_failure(e: Exception, task_fp: Path, predicates_fp: Path) -> str:
    if WithinPredicateConfig is None and any(
        _EXTENSION_KEYS.search(fp.read_text()) for fp in (task_fp, predicates_fp) if fp.is_file()
    ):
        return (
            "uses ACES within/during/where predicates, which the installed ACES lacks (needs the ACES "
            f"extension, ACES PRs #246/#247): {_first_line(e)}"
        )
    return _first_line(e)


def lint_task(
    task: str,
    task_fp: Path,
    datasets_dir: Path | None,
    use_datasets: bool = True,
) -> TaskReport:
    """Lints one task file, once per supported dataset (or with placeholder codes if it has none).

    Args:
        task: The task's name, for the report.
        task_fp: The task's ACES configuration file.
        datasets_dir: The directory of dataset folders, each with a ``predicates.yaml``.
        use_datasets: If false, lint with placeholder codes only (faster; skips dataset definitions).

    Returns:
        A :class:`TaskReport`, its findings merged over datasets, with the task's declared exceptions applied.
    """
    raw = yaml.safe_load(task_fp.read_text()) or {}
    metadata = raw.get("metadata") or {}
    supported = list(metadata.get("supported_datasets") or []) if use_datasets else []
    exceptions = {e["rule"]: e.get("reason") for e in (metadata.get("leakage_exceptions") or [])}
    unknown = sorted(set(exceptions) - set(RULES) - set(LEAKAGE_RULE_FAMILIES))

    per_dataset: list[tuple[str, list[Finding]]] = []
    with tempfile.TemporaryDirectory() as tmp:
        targets = [(ds, datasets_dir / ds / "predicates.yaml") for ds in supported if datasets_dir]
        if not targets:
            targets = [("(placeholders)", _placeholder_predicates(task_fp, Path(tmp)))]
        for ds, predicates_fp in targets:
            try:
                cfg = TaskExtractorConfig.load(task_fp, predicates_fp)
                timing = task_timing(cfg)
                found = lint_config(cfg) + lint_trivial_label(cfg, timing)
            except Exception as e:  # every failure to load or analyse is a finding
                found = [Finding("L0", ERROR, _load_failure(e, task_fp, predicates_fp))]
            per_dataset.append((ds, found))

    merged: dict[tuple[str, str, str], Finding] = {}
    for ds, found in per_dataset:
        for f in found:
            key = (f.rule, f.severity, f.message)
            if key not in merged:
                merged[key] = Finding(f.rule, f.severity, f.message)
            merged[key].datasets.append(ds)
    findings = sorted(merged.values(), key=lambda f: (f.rule, -SEVERITY_ORDER[f.severity], f.message))
    for f in findings:
        for key in (f.rule, family(f.rule)):
            if key in exceptions:
                f.declared, f.reason, f.severity = True, exceptions[key], INFO
                break
    if unknown:
        findings.insert(
            0, Finding("L0", ERROR, f"`leakage_exceptions` names unknown rules: {', '.join(unknown)}")
        )
    return TaskReport(task, [ds for ds, _ in per_dataset], findings)


def discover_tasks(tasks_dir: Path) -> dict[str, Path]:
    """Task name -> file for every ACES task file under ``tasks_dir`` (files with a ``trigger``)."""
    out = {}
    for fp in sorted(tasks_dir.rglob("*.yaml")):
        try:
            raw = yaml.safe_load(fp.read_text())
        except yaml.YAMLError:
            raw = {"trigger": None}
        if isinstance(raw, dict) and "trigger" in raw:
            out[fp.relative_to(tasks_dir).with_suffix("").as_posix()] = fp
    return out


def _lint_one(args: tuple[str, Path, Path | None, bool]) -> TaskReport:
    import logging

    logging.disable(logging.WARNING)
    return lint_task(*args)


def lint_tasks(
    tasks: dict[str, Path], datasets_dir: Path | None, use_datasets: bool = True, jobs: int = 1
) -> list[TaskReport]:
    args = [(name, fp, datasets_dir, use_datasets) for name, fp in tasks.items()]
    if jobs <= 1:
        return [_lint_one(a) for a in args]
    # Spawn, not fork: polars (and pytest plugins) start threads, and forking a multi-threaded process can
    # deadlock the workers.
    with ProcessPoolExecutor(max_workers=jobs, mp_context=multiprocessing.get_context("spawn")) as pool:
        return list(pool.map(_lint_one, args, chunksize=4))


def summarize(reports: list[TaskReport]) -> dict[str, dict[str, int]]:
    """Counts of tasks with at least one finding, per rule and severity (declared findings as ``info``)."""
    counts: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for r in reports:
        for f in r.findings:
            counts[f.rule][f.severity].add(r.task)
    return {rule: {sev: len(tasks) for sev, tasks in by.items()} for rule, by in sorted(counts.items())}


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point of ``meds-dev-lint-tasks``."""
    parser = argparse.ArgumentParser(
        prog="meds-dev-lint-tasks",
        description="Statically check MEDS-DEV task configurations for label leakage (no data needed).",
    )
    parser.add_argument("tasks", nargs="*", help="Task names to lint (default: every task).")
    parser.add_argument("--tasks-dir", type=Path, help="Directory of task files (default: MEDS-DEV's).")
    parser.add_argument(
        "--datasets-dir", type=Path, help="Directory of dataset folders (default: MEDS-DEV's)."
    )
    parser.add_argument(
        "--no-datasets", action="store_true", help="Lint with placeholder codes, not dataset predicates."
    )
    parser.add_argument("--json", type=Path, help="Write every task's findings to this JSON file.")
    parser.add_argument("--jobs", type=int, default=1, help="Parallel worker processes.")
    parser.add_argument(
        "--show", choices=[INFO, WARNING, ERROR], default=WARNING, help="Lowest severity to print."
    )
    parser.add_argument(
        "--fail-on",
        choices=[WARNING, ERROR, "never"],
        default=ERROR,
        help="Exit with status 1 if an undeclared finding is at least this severe.",
    )
    args = parser.parse_args(argv)

    tasks_dir = args.tasks_dir or Path(str(files("MEDS_DEV.tasks")))
    datasets_dir = args.datasets_dir or Path(str(files("MEDS_DEV.datasets")))
    tasks = discover_tasks(tasks_dir)
    if args.tasks:
        missing = sorted(set(args.tasks) - set(tasks))
        if missing:
            parser.error(f"unknown tasks: {', '.join(missing)}")
        tasks = {k: tasks[k] for k in args.tasks}

    reports = lint_tasks(tasks, datasets_dir, use_datasets=not args.no_datasets, jobs=args.jobs)

    show = SEVERITY_ORDER[args.show]
    for r in reports:
        for f in r.findings:
            if SEVERITY_ORDER[f.severity] >= show:
                ds = f" [{', '.join(f.datasets)}]" if f.datasets and f.datasets != r.datasets else ""
                print(f"{r.task}: {f.rule} {f.severity}{ds}: {f.message}")
    print(f"\n{len(reports)} tasks linted. Tasks with findings per rule:")
    for rule, by in summarize(reports).items():
        print(f"  {rule} {RULES[rule].title}: " + ", ".join(f"{n} {sev}" for sev, n in sorted(by.items())))

    if args.json:
        args.json.write_text(
            json.dumps(
                {
                    "rules": {k: dataclasses.asdict(v) for k, v in RULES.items()},
                    "summary": summarize(reports),
                    "tasks": [r.as_dict() for r in reports],
                },
                indent=2,
            )
        )

    if args.fail_on == "never":
        return 0
    threshold = SEVERITY_ORDER[args.fail_on]
    failing = [r for r in reports if (w := r.worst()) and SEVERITY_ORDER[w] >= threshold]
    return 1 if failing else 0


def cli() -> None:  # pragma: no cover - console script
    sys.exit(main())
