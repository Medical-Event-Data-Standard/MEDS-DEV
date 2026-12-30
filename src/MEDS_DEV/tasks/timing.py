"""Static timing analysis of an ACES task configuration: when each window and predicate reads the record.

This module is the generic half of the MEDS-DEV task leakage lint (``MEDS_DEV.tasks.leakage``). It depends
only on ACES's public configuration objects (:class:`aces.config.TaskExtractorConfig`, its windows and
predicates), needs no data, and is written so that it can move to ACES unchanged (as ``aces.timing``).

Every window endpoint and every predicate read is placed on one time axis, as a :class:`TimeRange` of offsets
from a reference time, by default the prediction time (``index_timestamp``):

- Windows chain from the trigger. A fixed offset (``trigger + 24h``) moves a bound by an exact amount; a
  bound set by an event (``start -> discharge``) can lie anywhere after (or, with ``<-``, before) the point
  it starts from; ``null`` bounds reach the start or the end of the record. Inclusivity is tracked at every
  bound.
- A plain predicate reads the row it is evaluated at. ``and``/``or`` predicates read what their inputs read.
  A ``within`` predicate reads its ``of`` predicate in ``[t + start, t + end]`` (widened by ``truncate``); a
  ``during`` predicate reads the latest ``opens`` and ``closes`` events at or before the row. Static
  (patient demographic) predicates have no time; ``_RECORD_END`` lies at or after every row.
- A predicate's *decision time* is when a positive value is settled: the latest input an ``and`` needs, the
  earliest an ``or`` needs, and for a ``within`` with a ``max`` (an absence or an upper bound) the end of its
  window, since only the whole window can show that something did not happen.

Ranges are over-approximations: every realization of the task lies inside them, but not every point of a range
is reachable. Offsets are seconds (floats), with ``math.inf`` for unbounded ends.

Examples:
    >>> from aces.config import (DerivedPredicateConfig, EventConfig, PlainPredicateConfig,
    ...                          TaskExtractorConfig, WindowConfig)
    >>> cfg = TaskExtractorConfig(
    ...     predicates={
    ...         "admission": PlainPredicateConfig("ADMISSION"),
    ...         "discharge": PlainPredicateConfig("DISCHARGE"),
    ...         "death": PlainPredicateConfig("MEDS_DEATH"),
    ...         "discharge_or_death": DerivedPredicateConfig("or(discharge, death)"),
    ...     },
    ...     trigger=EventConfig("admission"),
    ...     windows={
    ...         "input": WindowConfig(None, "trigger + 24h", True, True, index_timestamp="end"),
    ...         "gap": WindowConfig("trigger", "start + 48h", False, True, has={"discharge": "(None, 0)"}),
    ...         "target": WindowConfig("gap.end", "start -> discharge_or_death", False, True, label="death"),
    ...     },
    ... )
    >>> timing = task_timing(cfg)
    >>> print(timing.trigger)
    [-1d, -1d]
    >>> print(timing.windows["gap"].span)
    (-1d, +1d]
    >>> print(timing.windows["target"].span)
    (+1d, +inf)
    >>> print(timing.label_decided)
    (+1d, +inf)
"""

from __future__ import annotations

import dataclasses
import math
from functools import cached_property
from typing import TYPE_CHECKING, Any

from aces.config import DerivedPredicateConfig, PlainPredicateConfig
from aces.types import (
    ANY_EVENT_COLUMN,
    END_OF_RECORD_KEY,
    START_OF_RECORD_KEY,
    TemporalWindowBounds,
    ToEventWindowBounds,
)

try:  # The within/during predicates are an ACES extension (ACES PRs #246, #247); es-aces 0.8.2 lacks them.
    from aces.config import DuringPredicateConfig, WithinPredicateConfig
except ImportError:  # pragma: no cover - depends on the installed ACES
    DuringPredicateConfig = WithinPredicateConfig = None

if TYPE_CHECKING:
    from aces.config import TaskExtractorConfig

INF = math.inf
SPECIAL_PREDICATES = (ANY_EVENT_COLUMN, START_OF_RECORD_KEY, END_OF_RECORD_KEY)

#: The kinds of leaf a predicate can read.
PLAIN, STATIC = "plain", "static"


def format_offset(seconds: float) -> str:
    """Formats an offset in seconds as days, hours, minutes and seconds, with its sign.

    Examples:
        >>> format_offset(0), format_offset(86400 * 365), format_offset(-7 * 86400), format_offset(5400)
        ('0', '+365d', '-7d', '+1h30m')
        >>> format_offset(1.0), format_offset(INF), format_offset(-INF), format_offset(1.5)
        ('+1s', '+inf', '-inf', '+1.5s')
        >>> format_offset(273 * 86400 + 1), format_offset(-7 * 86400 + 1)
        ('+273d1s', '-6d23h59m59s')
    """
    if seconds == 0:
        return "0"
    sign = "+" if seconds > 0 else "-"
    value = abs(seconds)
    if value == INF:
        return f"{sign}inf"
    whole = int(value)
    parts = []
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60)):
        if whole >= size:
            parts.append(f"{whole // size}{unit}")
            whole %= size
    rest = whole + (value - int(value))
    if rest:
        parts.append(f"{int(rest) if rest == int(rest) else round(rest, 3)}s")
    return sign + "".join(parts)


@dataclasses.dataclass(frozen=True)
class Bound:
    """One end of a :class:`TimeRange`: an offset in seconds (``±inf`` for unbounded) and its inclusivity."""

    at: float
    inclusive: bool = True

    def __post_init__(self) -> None:
        if math.isinf(self.at) and self.inclusive:
            object.__setattr__(self, "inclusive", False)

    def __add__(self, other: Bound) -> Bound:
        total = self.at + other.at
        if math.isnan(total):  # +inf + -inf: an unbounded sum; callers fix the direction (see TimeRange).
            total = 0.0
        return Bound(total, self.inclusive and other.inclusive)


def _lo_key(b: Bound) -> tuple[float, int]:
    return (b.at, 0 if b.inclusive else 1)


def _hi_key(b: Bound) -> tuple[float, int]:
    return (b.at, 1 if b.inclusive else 0)


@dataclasses.dataclass(frozen=True)
class TimeRange:
    """A range of offsets from a reference time, with inclusive or exclusive bounds.

    Examples:
        >>> day = 86400
        >>> r = TimeRange.between(0, 30 * day, lo_inclusive=False)
        >>> print(r), print(r + TimeRange.point(-day)), print(-r)
        (0, +30d]
        (-1d, +29d]
        [-30d, 0)
        (None, None, None)
        >>> r.reaches_before(0), r.includes(0), r.reaches_after(0), r.includes(30 * day)
        (False, False, True, True)
        >>> print(r.union(TimeRange.between(-day, 0)))
        [-1d, +30d]
        >>> r.covers(TimeRange.between(day, 2 * day)), r.covers(TimeRange.between(0, day))
        (True, False)
        >>> print(TimeRange.between(-INF, 0) + TimeRange.between(0, INF))
        (-inf, +inf)
    """

    lo: Bound
    hi: Bound

    @classmethod
    def point(cls, at: float = 0.0) -> TimeRange:
        return cls(Bound(at), Bound(at))

    @classmethod
    def between(cls, lo: float, hi: float, lo_inclusive: bool = True, hi_inclusive: bool = True) -> TimeRange:
        return cls(Bound(lo, lo_inclusive), Bound(hi, hi_inclusive))

    def __add__(self, other: TimeRange) -> TimeRange:
        lo, hi = self.lo + other.lo, self.hi + other.hi
        # An unbounded end stays unbounded in its own direction (-inf + +inf only arises from an open range).
        if -INF in (self.lo.at, other.lo.at):
            lo = Bound(-INF)
        elif INF in (self.lo.at, other.lo.at):
            lo = Bound(INF)
        if INF in (self.hi.at, other.hi.at):
            hi = Bound(INF)
        elif -INF in (self.hi.at, other.hi.at):
            hi = Bound(-INF)
        return TimeRange(lo, hi)

    def __neg__(self) -> TimeRange:
        return TimeRange(Bound(-self.hi.at, self.hi.inclusive), Bound(-self.lo.at, self.lo.inclusive))

    def __sub__(self, other: TimeRange) -> TimeRange:
        return self + (-other)

    def union(self, other: TimeRange) -> TimeRange:
        return TimeRange(min(self.lo, other.lo, key=_lo_key), max(self.hi, other.hi, key=_hi_key))

    def reaches_before(self, t: float = 0.0) -> bool:
        """Whether the range contains an offset strictly before ``t``."""
        return self.lo.at < t

    def reaches_after(self, t: float = 0.0) -> bool:
        """Whether the range contains an offset strictly after ``t``."""
        return self.hi.at > t

    def covers(self, other: TimeRange) -> bool:
        """Whether every offset of ``other`` lies in this range."""
        return _lo_key(self.lo) <= _lo_key(other.lo) and _hi_key(self.hi) >= _hi_key(other.hi)

    def includes(self, t: float = 0.0) -> bool:
        lo_ok = self.lo.at < t or (self.lo.at == t and self.lo.inclusive)
        hi_ok = self.hi.at > t or (self.hi.at == t and self.hi.inclusive)
        return lo_ok and hi_ok

    def __str__(self) -> str:
        return (
            f"{'[' if self.lo.inclusive else '('}{format_offset(self.lo.at)}, "
            f"{format_offset(self.hi.at)}{']' if self.hi.inclusive else ')'}"
        )


ZERO = TimeRange.point(0.0)
ALWAYS = TimeRange(Bound(-INF), Bound(-INF))  # the decision time of static data: known before any event


def _and_decision(ranges: list[TimeRange]) -> TimeRange:
    return TimeRange(max((r.lo for r in ranges), key=_lo_key), max((r.hi for r in ranges), key=_hi_key))


def _or_decision(ranges: list[TimeRange]) -> TimeRange:
    return TimeRange(min((r.lo for r in ranges), key=_lo_key), max((r.hi for r in ranges), key=_hi_key))


@dataclasses.dataclass(frozen=True)
class Read:
    """A leaf a predicate reads, and when, relative to the row it is evaluated at (or to a reference time).

    Attributes:
        predicate: The plain or static predicate read, or a special column (``_ANY_EVENT``, ``_RECORD_START``,
            ``_RECORD_END``).
        kind: ``"plain"``, ``"static"``, or the special column's name.
        offset: When the leaf is read.
        via: The ``within``/``during`` predicates on the path from the predicate to the leaf.
        bounded: Whether a ``within`` on the path has a ``max`` (the leaf is read for an absence or an upper
            bound, so a later or extra event can turn the predicate false).
    """

    predicate: str
    kind: str
    offset: TimeRange
    via: tuple[str, ...] = ()
    bounded: bool = False

    def shifted(self, by: TimeRange, via: str | None = None, bounded: bool = False) -> Read:
        return Read(
            self.predicate,
            self.kind,
            self.offset + by,
            ((via,) if via else ()) + self.via,
            self.bounded or bounded,
        )


@dataclasses.dataclass(frozen=True)
class Literal:
    """One condition of a term of a predicate's positive cases (see :func:`evidence_terms`).

    ``kind`` is ``"plain"`` for a plain predicate that must be present at ``offset``; anything else
    (``"static"``, ``"bounded"`` for a ``within`` with a ``max``, ``"during"``, a special column) is a
    condition that a single event cannot satisfy by itself.
    """

    predicate: str
    kind: str
    offset: TimeRange


def _within_span(p: Any) -> TimeRange:
    lo = Bound(-INF) if p.start_offset is None else Bound(p.start_offset.total_seconds(), p.start_inclusive)
    hi = Bound(INF) if p.end_offset is None else Bound(p.end_offset.total_seconds(), p.end_inclusive)
    span = TimeRange(lo, hi)
    if p.truncate:
        span = span + _truncation_slack(p.truncate)
    return span


def _truncation_slack(truncate: str) -> TimeRange:
    """Flooring both timestamps to ``truncate`` moves their difference by less than one unit either way."""
    from aces.utils import parse_timedelta

    try:
        unit = parse_timedelta(truncate).total_seconds()
    except Exception:  # polars-only units (mo, q, y): bound them generously
        unit = {"mo": 31, "q": 92, "y": 366}.get(truncate.lstrip("0123456789"), 366) * 86400
        unit *= int("".join(c for c in truncate if c.isdigit()) or 1)
    return TimeRange.between(-unit, unit, False, False)


class PredicateTiming:
    """When each predicate of a task reads the record and when a positive value of it is settled.

    Offsets are relative to the row the predicate is evaluated at.

    Examples:
        >>> from aces.config import DerivedPredicateConfig, PlainPredicateConfig
        >>> preds = {
        ...     "a": PlainPredicateConfig("A"),
        ...     "b": PlainPredicateConfig("B"),
        ...     "a_and_b": DerivedPredicateConfig("and(a, b)"),
        ... }
        >>> timing = PredicateTiming(preds)
        >>> [(r.predicate, str(r.offset)) for r in timing.reads("a_and_b")]
        [('a', '[0, 0]'), ('b', '[0, 0]')]
        >>> print(timing.decided("a_and_b"))
        [0, 0]
        >>> [(r.predicate, str(r.offset)) for r in timing.reads("_RECORD_END")]
        [('_RECORD_END', '[0, +inf)')]
    """

    def __init__(self, predicates: dict[str, Any]):
        self.predicates = predicates
        self._reads: dict[str, list[Read]] = {}
        self._decided: dict[str, TimeRange] = {}

    def is_static(self, name: str) -> bool:
        p = self.predicates.get(name)
        return bool(p is not None and getattr(p, "static", False))

    def reads(self, name: str) -> list[Read]:
        """Every leaf ``name`` reads, relative to the row it is evaluated at."""
        if name not in self._reads:
            self._reads[name] = self._compute_reads(name)
        return self._reads[name]

    def _compute_reads(self, name: str) -> list[Read]:
        if name == END_OF_RECORD_KEY:
            return [Read(name, name, TimeRange(Bound(0.0), Bound(INF)))]
        if name == START_OF_RECORD_KEY:
            return [Read(name, name, TimeRange(Bound(-INF), Bound(0.0)))]
        if name == ANY_EVENT_COLUMN:
            return [Read(name, name, ZERO)]
        p = self.predicates[name]
        if isinstance(p, PlainPredicateConfig):
            return [Read(name, STATIC if p.static else PLAIN, ZERO)]
        if isinstance(p, DerivedPredicateConfig):
            return [r for child in p.input_predicates for r in self.reads(child)]
        if WithinPredicateConfig is not None and isinstance(p, WithinPredicateConfig):
            span = _within_span(p)
            out = []
            for r in self.reads(p.of):
                shifted = r.shifted(span, via=name, bounded=p.max is not None)
                if r.kind == END_OF_RECORD_KEY:  # the record ends at or after the row
                    shifted = dataclasses.replace(shifted, offset=_clip(shifted.offset, lo=0.0))
                elif r.kind == START_OF_RECORD_KEY:
                    shifted = dataclasses.replace(shifted, offset=_clip(shifted.offset, hi=0.0))
                out.append(shifted)
            return out
        if DuringPredicateConfig is not None and isinstance(p, DuringPredicateConfig):
            slack = _truncation_slack(p.truncate) if p.truncate else ZERO
            opens = TimeRange(Bound(-INF), Bound(0.0, True)) + slack
            closes = TimeRange(Bound(-INF), Bound(0.0, not p.end_inclusive)) + slack
            return [r.shifted(opens, via=name) for r in self.reads(p.opens)] + [
                r.shifted(closes, via=name) for r in self.reads(p.closes)
            ]
        raise TypeError(f"Unsupported predicate configuration for '{name}': {type(p).__name__}")

    def decided(self, name: str) -> TimeRange:
        """When a positive value of ``name`` is settled, relative to the row it is evaluated at."""
        if name not in self._decided:
            self._decided[name] = self._compute_decided(name)
        return self._decided[name]

    def _compute_decided(self, name: str) -> TimeRange:
        if name in (ANY_EVENT_COLUMN, END_OF_RECORD_KEY):
            return ZERO
        if name == START_OF_RECORD_KEY:
            return ALWAYS
        p = self.predicates[name]
        if isinstance(p, PlainPredicateConfig):
            return ALWAYS if p.static else ZERO
        if isinstance(p, DerivedPredicateConfig):
            children = [self.decided(c) for c in p.input_predicates]
            return _and_decision(children) if p.is_and else _or_decision(children)
        if WithinPredicateConfig is not None and isinstance(p, WithinPredicateConfig):
            span = _within_span(p)
            of = self.decided(p.of)
            if p.max is None:  # presence: settled once the min-th event is seen
                return of + span
            # An absence or an upper bound is settled only when the whole window has been seen.
            later = TimeRange(Bound(max(of.lo.at, 0.0)), Bound(max(of.hi.at, 0.0)))
            return TimeRange(span.hi, span.hi) + later
        if DuringPredicateConfig is not None and isinstance(p, DuringPredicateConfig):
            return ZERO + (_truncation_slack(p.truncate) if p.truncate else ZERO)
        raise TypeError(f"Unsupported predicate configuration for '{name}': {type(p).__name__}")

    def evidence_terms(self, name: str, limit: int = 4096) -> list[frozenset[Literal]] | None:
        """The ways ``name`` can be positive at a row, as a disjunction of conjunctions of :class:`Literal`.

        Returns ``None`` if there are more than ``limit`` terms.

        Examples:
            >>> from aces.config import DerivedPredicateConfig, PlainPredicateConfig
            >>> timing = PredicateTiming({
            ...     "a": PlainPredicateConfig("A"), "b": PlainPredicateConfig("B"),
            ...     "c": PlainPredicateConfig("C"),
            ...     "b_or_c": DerivedPredicateConfig("or(b, c)"),
            ...     "x": DerivedPredicateConfig("and(a, b_or_c)"),
            ... })
            >>> sorted(sorted(lit.predicate for lit in term) for term in timing.evidence_terms("x"))
            [['a', 'b'], ['a', 'c']]
        """
        try:
            return self._terms(name, limit)
        except _TooManyTermsError:
            return None

    def _terms(self, name: str, limit: int) -> list[frozenset[Literal]]:
        if name in SPECIAL_PREDICATES:
            return [frozenset({Literal(name, name, self.reads(name)[0].offset)})]
        p = self.predicates[name]
        if isinstance(p, PlainPredicateConfig):
            return [frozenset({Literal(name, STATIC if p.static else PLAIN, ZERO)})]
        if isinstance(p, DerivedPredicateConfig):
            parts = [self._terms(c, limit) for c in p.input_predicates]
            if p.is_or:
                out = [t for part in parts for t in part]
            else:
                out = [frozenset()]
                for part in parts:
                    out = [a | b for a in out for b in part]
                    if len(out) > limit:
                        raise _TooManyTermsError
            if len(out) > limit:
                raise _TooManyTermsError
            return out
        if WithinPredicateConfig is not None and isinstance(p, WithinPredicateConfig):
            span = _within_span(p)
            if p.max is not None:
                return [frozenset({Literal(name, "bounded", span)})]
            return [
                frozenset(dataclasses.replace(lit, offset=lit.offset + span) for lit in term)
                for term in self._terms(p.of, limit)
            ]
        if DuringPredicateConfig is not None and isinstance(p, DuringPredicateConfig):
            return [frozenset({Literal(name, "during", TimeRange(Bound(-INF), Bound(0.0)))})]
        raise TypeError(f"Unsupported predicate configuration for '{name}': {type(p).__name__}")


class _TooManyTermsError(Exception):
    pass


def _clip(r: TimeRange, lo: float | None = None, hi: float | None = None) -> TimeRange:
    new_lo, new_hi = r.lo, r.hi
    if lo is not None and new_lo.at < lo:
        new_lo = Bound(lo)
    if hi is not None and new_hi.at > hi:
        new_hi = Bound(hi)
    return TimeRange(new_lo, new_hi)


@dataclasses.dataclass(frozen=True)
class Step:
    """How a window bound is placed relative to the point it references.

    ``kind`` is ``"offset"`` (a fixed offset, possibly zero), ``"event"`` (the nearest ``predicate`` event
    after or before), ``"record_start"`` or ``"record_end"``; ``offset`` is the range of the move.
    """

    kind: str
    offset: TimeRange
    predicate: str | None = None


def _step(expr: Any, zero_ok: bool) -> Step:
    if expr is None:
        return Step("offset", ZERO)
    if isinstance(expr, TemporalWindowBounds):
        return Step("offset", TimeRange.point(expr.window_size.total_seconds()))
    if isinstance(expr, ToEventWindowBounds):
        before = expr.end_event.startswith("-")
        pred = expr.end_event.lstrip("-")
        if pred == START_OF_RECORD_KEY:
            return Step("record_start", TimeRange(Bound(-INF), Bound(0.0)), pred)
        if pred == END_OF_RECORD_KEY:
            return Step("record_end", TimeRange(Bound(0.0), Bound(INF)), pred)
        if before:
            return Step("event", TimeRange(Bound(-INF), Bound(0.0, zero_ok)), pred)
        return Step("event", TimeRange(Bound(0.0, zero_ok), Bound(INF)), pred)
    raise TypeError(f"Unsupported window bound: {expr!r}")  # pragma: no cover


@dataclasses.dataclass
class WindowTiming:
    """Where a window lies, relative to the reference time.

    Attributes:
        start: Where the window's start can lie.
        end: Where the window's end can lie.
        span: The times of the events the window covers (its inclusivity applied).
        steps: How each bound is placed (``{"start": Step, "end": Step}``).
        root: ``"start"`` or ``"end"``, the bound placed relative to another window or the trigger.
    """

    name: str
    start: TimeRange
    end: TimeRange
    span: TimeRange
    steps: dict[str, Step]
    root: str


@dataclasses.dataclass
class TaskTiming:
    """The timing of a whole task, relative to its prediction time (or the trigger, if it has none).

    Attributes:
        reference: ``"index_timestamp"`` (the prediction time) or ``"trigger"``.
        index_point: The window bound used as the prediction time (``"input.end"``), or ``None``.
        trigger: Where the trigger event lies.
        trigger_reads: What the trigger predicate (and its ``every``/``until``) reads.
        windows: Each window's :class:`WindowTiming`.
        constraint_reads: For each window, the reads of each of its ``has`` predicates.
        bound_reads: For each window bound placed by an event, what that event's predicate reads.
        label_window, label_predicate: The labeled window and its predicate (or ``None``).
        label_reads: What the label predicate reads over the label window.
        label_decided: When a positive label is settled.
        predicates: The :class:`PredicateTiming` of the task's predicates (relative to their rows).
    """

    cfg: TaskExtractorConfig
    reference: str
    index_point: str | None
    trigger: TimeRange
    trigger_reads: list[Read]
    windows: dict[str, WindowTiming]
    constraint_reads: dict[str, dict[str, list[Read]]]
    bound_reads: dict[tuple[str, str], list[Read]]
    label_window: str | None
    label_predicate: str | None
    label_reads: list[Read]
    label_decided: TimeRange | None
    predicates: PredicateTiming
    _parents: dict[str, tuple[str, Step]]

    def offset(self, point: str, reference: str | None = None) -> TimeRange:
        """Where window bound ``point`` (``"trigger"`` or ``"<window>.start|end"``) lies relative to another.

        ``reference`` defaults to this timing's reference (the prediction time, else the trigger).
        """
        return _relative(self._parents, point, reference or self._reference_point)

    @cached_property
    def _reference_point(self) -> str:
        return self.index_point or "trigger"

    def path(self, point: str) -> list[tuple[str, Step]]:
        """The bounds from the trigger to ``point`` and how each is placed."""
        out = []
        while point != "trigger":
            parent, step = self._parents[point]
            out.append((point, step))
            point = parent
        return out[::-1]


def _relative(parents: dict[str, tuple[str, Step]], point: str, reference: str) -> TimeRange:
    def chain(p: str) -> list[str]:
        out = [p]
        while p != "trigger":
            p = parents[p][0]
            out.append(p)
        return out

    a, b = chain(point), chain(reference)
    common = next(p for p in a if p in set(b))

    def from_common(c: list[str]) -> TimeRange:
        total = ZERO
        for p in c[: c.index(common)]:
            total = total + parents[p][1].offset
        return total

    return from_common(a) - from_common(b)


def task_timing(cfg: TaskExtractorConfig) -> TaskTiming:
    """Places every window and predicate read of ``cfg`` relative to the prediction time.

    Args:
        cfg: A loaded ACES task configuration.

    Returns:
        The task's :class:`TaskTiming`. Without an ``index_timestamp``, offsets are relative to the trigger.

    Examples:
        A window from 24 hours after admission to discharge or death, labeled by death, predicted at 24h:

        >>> from aces.config import (DerivedPredicateConfig, EventConfig, PlainPredicateConfig,
        ...                          TaskExtractorConfig, WindowConfig)
        >>> cfg = TaskExtractorConfig(
        ...     predicates={
        ...         "admission": PlainPredicateConfig("ADMISSION"),
        ...         "discharge": PlainPredicateConfig("DISCHARGE"),
        ...         "death": PlainPredicateConfig("MEDS_DEATH"),
        ...     },
        ...     trigger=EventConfig("admission"),
        ...     windows={
        ...         "input": WindowConfig(None, "trigger + 24h", True, True, index_timestamp="end"),
        ...         "target": WindowConfig("input.end", "start -> discharge", False, True, label="death"),
        ...     },
        ... )
        >>> timing = task_timing(cfg)
        >>> timing.index_point, str(timing.trigger)
        ('input.end', '[-1d, -1d]')
        >>> print(timing.windows["input"].span)
        (-inf, 0]
        >>> [(r.predicate, str(r.offset)) for r in timing.label_reads]
        [('death', '(0, +inf)')]
        >>> print(timing.offset("target.end", "trigger"))
        (+1d, +inf)
    """
    parents: dict[str, tuple[str, Step]] = {}
    for name, w in cfg.windows.items():
        root = w.root_node
        other = "end" if root == "start" else "start"
        ref = ".".join(w.referenced_event)
        root_expr = w.start_endpoint_expr if root == "start" else w.end_endpoint_expr
        other_expr = w.end_endpoint_expr if root == "start" else w.start_endpoint_expr
        # A bound placed from another window or the trigger looks strictly past it (ACES searches with
        # exclusive ends); the other bound may coincide with the root if the window includes its root.
        root_inclusive = w.start_inclusive if root == "start" else w.end_inclusive
        parents[f"{name}.{root}"] = (ref, _step(root_expr, zero_ok=False))
        parents[f"{name}.{other}"] = (f"{name}.{root}", _step(other_expr, zero_ok=root_inclusive))

    index_point = None
    if cfg.index_timestamp_window:
        index_point = (
            f"{cfg.index_timestamp_window}.{cfg.windows[cfg.index_timestamp_window].index_timestamp}"
        )
    reference = index_point or "trigger"

    def rel(p: str) -> TimeRange:
        return _relative(parents, p, reference)

    timing = PredicateTiming(cfg.predicates)

    windows, constraint_reads, bound_reads = {}, {}, {}
    for name, w in cfg.windows.items():
        start, end = rel(f"{name}.start"), rel(f"{name}.end")
        span = TimeRange(
            Bound(start.lo.at, start.lo.inclusive and w.start_inclusive),
            Bound(end.hi.at, end.hi.inclusive and w.end_inclusive),
        )
        steps = {side: parents[f"{name}.{side}"][1] for side in ("start", "end")}
        windows[name] = WindowTiming(name, start, end, span, steps, w.root_node)
        constraint_reads[name] = {
            pred: [r.shifted(span) for r in timing.reads(pred)] for pred in (w.has or {})
        }
        for side, step in steps.items():
            if step.kind == "event":
                where = start if side == "start" else end
                bound_reads[(name, side)] = [r.shifted(where) for r in timing.reads(step.predicate)]

    trigger_at = rel("trigger")
    trigger_reads = [r.shifted(trigger_at) for r in timing.reads(cfg.trigger.predicate)]
    if getattr(cfg.trigger, "every", None):
        # A series of times from each trigger event: the event and the absence of 'until' lie before it.
        before = TimeRange(Bound(-INF), Bound(0.0))
        trigger_reads = [r.shifted(before) for r in trigger_reads]
        if cfg.trigger.until:
            trigger_reads += [r.shifted(trigger_at + before) for r in timing.reads(cfg.trigger.until)]

    label_window = cfg.label_window
    label_predicate = cfg.windows[label_window].label if label_window else None
    label_reads, label_decided = [], None
    if label_window:
        rows = windows[label_window].span
        label_reads = [r.shifted(rows) for r in timing.reads(label_predicate)]
        label_decided = timing.decided(label_predicate) + rows

    return TaskTiming(
        cfg=cfg,
        reference="index_timestamp" if index_point else "trigger",
        index_point=index_point,
        trigger=trigger_at,
        trigger_reads=trigger_reads,
        windows=windows,
        constraint_reads=constraint_reads,
        bound_reads=bound_reads,
        label_window=label_window,
        label_predicate=label_predicate,
        label_reads=label_reads,
        label_decided=label_decided,
        predicates=timing,
        _parents=parents,
    )
