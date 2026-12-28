"""Task templates: one ACES configuration and a table stand for a family of near-identical tasks.

A folder under ``tasks/`` that holds both files is a *collection*:

- ``template.yml``: a task file with ``{{ column }}`` placeholders. It is valid YAML, so quote a value or key
  that starts with a placeholder. A key that is only a placeholder is left out in rows where the column is
  ``null``, for a part that only some tasks have.
- ``table.yml``: ``rows``, one mapping per task, and optionally ``defaults`` for columns a row leaves out.

Each row stands for the task ``<folder>/<key>``, which is registered in ``TASKS`` like any other. The files
end in ``.yml`` so that tools that look for task files (``**/*.yaml``) do not take them for tasks.

Three columns are reserved. ``key`` names the task. ``supported_datasets`` lists the datasets it runs on.
``status`` marks a row that is kept but is not a task: it is not registered, tested or published. With a
status of the listing rule (``TOO_FEW``, ``ONE_DATASET``, ``NO_DATA``) a row has no supported dataset; to
activate it, give it datasets and remove its status. ``VAGUE`` rows keep their datasets, and one line of the
table (``activate: [VAGUE]``) turns all of them into tasks.

A task may also state the standard codes of its predicates (``metadata.predicate_codes``); each dataset's
``predicates.yaml`` says once how it writes the codes of a vocabulary (``metadata.code_rules``, which ACES
ignores), and :func:`predicates_for_task` combines the two. So a long table needs no per-dataset predicates.
"""

import argparse
import copy
import hashlib
import itertools
import logging
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

TEMPLATE_FN = "template.yml"
TABLE_FN = "table.yml"
STATUSES = {
    "TOO_FEW": "fewer than 10 positives or negatives in a split on every dataset checked",
    "ONE_DATASET": "meets the listing rule on one dataset only",
    "NO_DATA": "no code of this row in the released code list of any dataset checked",
    "VAGUE": "meets the listing rule, but the category is a remainder and not one condition",
}
# Statuses that say nothing about the data: the rows keep their datasets, and a table can activate them.
SWITCHABLE = ("VAGUE",)

_PLACEHOLDER = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")
_KEY = re.compile(r"[a-z0-9][a-z0-9_]*")
_CODE = re.compile(r"[A-Za-z0-9.-]+")


class _Dumper(getattr(yaml, "CSafeDumper", yaml.SafeDumper)):
    def ignore_aliases(self, data: Any) -> bool:
        return True


def _load(path: Path) -> Any:
    return yaml.load(path.read_text(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def dump(config: dict[str, Any]) -> str:
    """The YAML text of an expanded task. Its sha256 identifies the task definition, so it must stay stable.

    Examples:
        >>> print(dump({"trigger": "a", "predicates": {"a": "???"}}), end="")
        trigger: a
        predicates:
          a: ???
    """
    return yaml.dump(config, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=110)


def fill(node: Any, row: dict[str, Any], used: set[str] | None = None) -> Any:
    """Replace the placeholders in ``node`` with the values of ``row``; ``used`` collects the columns read.

    A string that is only a placeholder becomes the value with its type (a list stays a list); inside a longer
    string the value must be a string or an integer. A key that is only a placeholder with the value ``None``
    is left out with everything below it, and so is a mapping that has no entry left because of that. In a
    list, a placeholder that stands for a list adds its members.

    Examples:
        >>> row = {"key": "m81", "days": 364, "codes": ["M81"]}
        >>> fill({"icd10_{{ key }}": {"icd10cm": "{{ codes }}", "end": "start + {{ days }}d"}}, row)
        {'icd10_m81': {'icd10cm': ['M81'], 'end': 'start + 364d'}}
        >>> fill(["{{ codes }}", "{{ past }}", "{{ key }}"], {**row, "past": ["Z87.310"]})
        ['M81', 'Z87.310', 'm81']
        >>> optional = {"who": {"{{ sex }}": {"code": "{{ sex_codes }}"}}, "has": {"a": 1, "{{ sex }}": 2}}
        >>> fill(optional, {"sex": "female", "sex_codes": "F"})
        {'who': {'female': {'code': 'F'}}, 'has': {'a': 1, 'female': 2}}
        >>> fill(optional, {"sex": None})
        {'has': {'a': 1}}
        >>> fill("{{ name }}", row)
        Traceback (most recent call last):
            ...
        ValueError: placeholder 'name' is not a column of the table
        >>> fill("codes {{ codes }}", row)
        Traceback (most recent call last):
            ...
        ValueError: column 'codes' is used inside a string, so it must be a string or an integer, not ['M81']
        >>> fill("{{ Key }}", row)
        Traceback (most recent call last):
            ...
        ValueError: malformed placeholder in '{{ Key }}'
        >>> fill({"{{ key }}": 1, "m81": 2}, row)
        Traceback (most recent call last):
            ...
        ValueError: two keys of the template become 'm81'
    """
    used = set() if used is None else used

    def value(name: str) -> Any:
        if name not in row:
            raise ValueError(f"placeholder {name!r} is not a column of the table")
        used.add(name)
        return row[name]

    def inline(match: re.Match) -> str:
        v = value(match[1])
        if isinstance(v, bool) or not isinstance(v, str | int):
            raise ValueError(
                f"column {match[1]!r} is used inside a string, so it must be a string or an integer, "
                f"not {v!r}"
            )
        return str(v)

    if isinstance(node, dict):
        out: dict[Any, Any] = {}
        for k, v in node.items():
            new = fill(k, row, used)
            if new is None:
                continue
            if new in out:
                raise ValueError(f"two keys of the template become {new!r}")
            filled = fill(v, row, used)
            if filled != {} or v == {}:
                out[new] = filled
        return out
    if isinstance(node, list):
        out = []
        for v in node:
            new = fill(v, row, used)
            out += new if isinstance(v, str) and isinstance(new, list) else [new]
        return out
    if not isinstance(node, str):
        return node
    rest = _PLACEHOLDER.sub("", node)
    if "{{" in rest or "}}" in rest:
        raise ValueError(f"malformed placeholder in {node!r}")
    if whole := _PLACEHOLDER.fullmatch(node):
        return copy.deepcopy(value(whole[1]))
    return _PLACEHOLDER.sub(inline, node)


@dataclass(frozen=True)
class Collection:
    """A template and its table.

    ``rows`` are complete (defaults filled in) and in table order. ``activate`` names the switchable statuses
    whose rows are tasks.
    """

    name: str
    template: dict[str, Any]
    rows: list[dict[str, Any]]
    activate: tuple[str, ...] = ()

    @property
    def active(self) -> list[dict[str, Any]]:
        return [r for r in self.rows if not r.get("status") or r["status"] in self.activate]

    @property
    def unlisted(self) -> dict[str, dict[str, Any]]:
        active = {r["key"] for r in self.active}
        return {r["key"]: r for r in self.rows if r["key"] not in active}

    def expand(self, row: dict[str, Any]) -> dict[str, Any]:
        """The task configuration a row stands for."""
        used = {"key", "status", "supported_datasets"}
        try:
            config = fill(self.template, row, used)
        except ValueError as e:
            raise ValueError(f"{self.name}/{row['key']}: {e}") from e
        if unused := sorted(set(row) - used):
            raise ValueError(f"{self.name}: the template uses no column {unused}")
        return config

    def tasks(self, unlisted: bool = False) -> dict[str, dict[str, Any]]:
        """Task name to configuration, for the active rows (``unlisted``: for every row)."""
        return {f"{self.name}/{r['key']}": self.expand(r) for r in (self.rows if unlisted else self.active)}


def load_collection(folder: Path, name: str) -> Collection:
    """Read and check the collection in ``folder``.

    Examples:
        >>> def load(table):
        ...     with yaml_disk({"c/template.yml": {"trigger": "{{ key }}"}, "c/table.yml": table}) as d:
        ...         return load_collection(d / "c", "c")
        >>> c = load({"defaults": {"supported_datasets": []}, "rows": [
        ...     {"key": "m81", "supported_datasets": ["MIMIC-IV"]}, {"key": "a20", "status": "NO_DATA"}]})
        >>> c.tasks()
        {'c/m81': {'trigger': 'm81'}}
        >>> list(c.tasks(unlisted=True))
        ['c/m81', 'c/a20']
        >>> table = {"rows": [{"key": "m79", "status": "VAGUE", "supported_datasets": ["MIMIC-IV"]}]}
        >>> list(load(table).tasks()), list(load({"activate": ["VAGUE"], **table}).tasks())
        ([], ['c/m79'])
        >>> load({"activate": ["TOO_FEW"], **table})
        Traceback (most recent call last):
            ...
        ValueError: c/table.yml: `activate` may only list VAGUE
        >>> load({"rows": [{"key": "a", "supported_datasets": ["X"]}, {"key": "a", "status": "NO_DATA"}]})
        Traceback (most recent call last):
            ...
        ValueError: c/table.yml: key 'a' is used twice
        >>> load({"rows": [{"key": "A/b"}]})
        Traceback (most recent call last):
            ...
        ValueError: c/table.yml: key 'A/b' must be lower-case letters, digits and underscores
        >>> load({"rows": [{"key": "a", "supported_datasets": ["X"], "status": "TOO_FEW"}]})
        Traceback (most recent call last):
            ...
        ValueError: c/table.yml: a: a row has either supported_datasets or a status (TOO_FEW, ...)
        >>> load({"rows": [{"key": "a", "status": "SOON"}]})
        Traceback (most recent call last):
            ...
        ValueError: c/table.yml: a: unknown status 'SOON'
        >>> load([])
        Traceback (most recent call last):
            ...
        ValueError: c/table.yml must hold `rows` and optionally `defaults` and `activate`
    """
    template, table = _load(folder / TEMPLATE_FN), _load(folder / TABLE_FN)
    where = f"{name}/{TABLE_FN}"
    if not isinstance(template, dict):
        raise ValueError(f"{name}/{TEMPLATE_FN} must hold a task configuration")
    if not isinstance(table, dict) or "rows" not in table or set(table) - {"rows", "defaults", "activate"}:
        raise ValueError(f"{where} must hold `rows` and optionally `defaults` and `activate`")
    activate = tuple(table.get("activate") or ())
    if set(activate) - set(SWITCHABLE):
        raise ValueError(f"{where}: `activate` may only list {', '.join(SWITCHABLE)}")
    rows, seen = [], set()
    for raw in table["rows"]:
        row = {**(table.get("defaults") or {}), **raw}
        key, status = row.get("key"), row.get("status")
        if not isinstance(key, str) or not _KEY.fullmatch(key):
            raise ValueError(f"{where}: key {key!r} must be lower-case letters, digits and underscores")
        if key in seen:
            raise ValueError(f"{where}: key {key!r} is used twice")
        seen.add(key)
        if status is not None and status not in STATUSES:
            raise ValueError(f"{where}: {key}: unknown status {status!r}")
        row.setdefault("supported_datasets", [])
        no_data = status is not None and status not in SWITCHABLE
        if bool(row["supported_datasets"]) == no_data:
            listing = ", ".join(s for s in STATUSES if s not in SWITCHABLE)
            raise ValueError(f"{where}: {key}: a row has either supported_datasets or a status ({listing})")
        rows.append(row)
    return Collection(name, template, rows, activate)


def find_collections(tasks_dir: Path) -> dict[str, Collection]:
    """The collections under ``tasks_dir``, by folder name.

    Examples:
        >>> with yaml_disk({"a/template.yml": {"trigger": "x"}}) as d:
        ...     find_collections(d)
        Traceback (most recent call last):
            ...
        FileNotFoundError: a holds only one of template.yml and table.yml
    """
    out = {}
    folders = {p.parent for fn in (TEMPLATE_FN, TABLE_FN) for p in tasks_dir.rglob(fn)}
    for folder in sorted(folders):
        name = folder.relative_to(tasks_dir).as_posix()
        if not ((folder / TEMPLATE_FN).is_file() and (folder / TABLE_FN).is_file()):
            raise FileNotFoundError(f"{name} holds only one of {TEMPLATE_FN} and {TABLE_FN}")
        out[name] = load_collection(folder, name)
    return out


def check_collisions(tasks_dir: Path, collections: dict[str, Collection]) -> None:
    """A row, active or not, may not have the name of a task file.

    Examples:
        >>> tree = {"a/template.yml": {"trigger": "x"}, "a/b.yaml": {"trigger": "x"},
        ...         "a/table.yml": {"rows": [{"key": "b", "status": "NO_DATA"}]}}
        >>> with yaml_disk(tree) as d:
        ...     check_collisions(d, find_collections(d))
        Traceback (most recent call last):
            ...
        ValueError: a/b is both a row of a/table.yml and a task file
    """
    for c in collections.values():
        for row in c.rows:
            if (tasks_dir / c.name / f"{row['key']}.yaml").exists():
                raise ValueError(
                    f"{c.name}/{row['key']} is both a row of {c.name}/{TABLE_FN} and a task file"
                )


def _cache_root() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "meds_dev" / "tasks"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".", suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    Path(tmp).replace(path)


def materialize(tasks: dict[str, dict[str, Any]], root: Path | None = None) -> dict[str, Path]:
    """Write expanded tasks as files, because ACES and zero-shot models read a task from a path.

    The default root is the user's cache, or a temporary folder where that cannot be written. The files are
    named by their content, so processes and MEDS-DEV versions can share the cache.

    Examples:
        >>> with yaml_disk({"x/.gitkeep": ""}) as d:
        ...     fp = materialize({"c/m81": {"trigger": "a"}}, d)["c/m81"]
        ...     print(fp.relative_to(d).as_posix(), fp.read_text().strip())
        ...     _ = fp.write_text("damaged")
        ...     print(materialize({"c/m81": {"trigger": "a"}}, d)["c/m81"].read_text().strip())
        6f1fd2393b3d/c/m81.yaml trigger: a
        trigger: a
    """

    def write_all(base: Path) -> dict[str, Path]:
        out = {}
        for name, config in tasks.items():
            text = dump(config)
            path = base / hashlib.sha256(text.encode()).hexdigest()[:12] / f"{name}.yaml"
            if not path.is_file() or path.read_text() != text:
                _write(path, text)
            out[name] = path
        return out

    if root is not None:
        return write_all(root)
    try:
        return write_all(_cache_root())
    except (OSError, RuntimeError) as e:
        logger.warning(f"Cannot write expanded tasks to the user cache ({e}); using a temporary folder.")
        return write_all(Path(tempfile.mkdtemp(prefix="meds_dev_tasks_")))


def render_codes(codes: dict[str, list[str]], rules: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """The ACES predicate for the standard codes of one concept on one dataset, or ``None`` without a code.

    ``rules`` has one entry per vocabulary the dataset uses: a ``regex`` in which ``{codes}`` stands for the
    alternatives, and ``dots: false`` where the dataset writes ICD codes without the dot. Whether a code also
    matches the codes below it is up to the regex.

    Examples:
        >>> rules = {"icd10cm": {"regex": "^DIAGNOSIS//ICD//10CM//({codes})", "dots": False},
        ...          "icd9cm": {"regex": "^DIAGNOSIS//ICD//9CM//({codes})", "dots": False}}
        >>> render_codes({"icd10cm": ["M81"], "icd9cm": ["733.0"], "snomed": ["64859006"]}, rules)
        {'code': {'regex': '^DIAGNOSIS//ICD//10CM//(M81)|^DIAGNOSIS//ICD//9CM//(7330)'}}
        >>> render_codes({"icd9cm": ["733.0", "733.1"]}, {"icd9cm": {"regex": "^ICD9CM//({codes})"}})
        {'code': {'regex': '^ICD9CM//(733[.]0|733[.]1)'}}
        >>> print(render_codes({"icd10cm": []}, rules))
        None
        >>> render_codes({"icd10cm": ["M8.*"]}, rules)
        Traceback (most recent call last):
            ...
        ValueError: 'M8.*' is not a code
    """
    parts = []
    for vocabulary, rule in rules.items():
        listed = codes.get(vocabulary) or []
        for c in listed:
            if not isinstance(c, str) or not _CODE.fullmatch(c):
                raise ValueError(f"{c!r} is not a code")
        if listed:
            dots = rule.get("dots", True)
            alternatives = "|".join(c.replace(".", "[.]" if dots else "") for c in listed)
            parts.append(rule["regex"].replace("{codes}", alternatives))
    return {"code": {"regex": "|".join(parts)}} if parts else None


def predicates_for_task(
    predicate_codes: dict[str, dict[str, list[str]]] | None,
    predicates_fp: Path,
    output_fp: Path,
    fallback_fp: Path | None = None,
) -> Path:
    """The predicates file to run a task with.

    Adds the predicates in ``predicate_codes`` that ``predicates_fp`` does not define, written with the code
    rules of ``predicates_fp`` (else of ``fallback_fp``). A definition in ``predicates_fp`` always wins.
    Without anything to add, ``predicates_fp`` itself is returned.

    Examples:
        >>> rules = {"icd10cm": {"regex": "^ICD10CM//({codes})"}}
        >>> codes = {"icd10_m81": {"icd10cm": ["M81"]}}
        >>> tree = {"p.yaml": {"metadata": {"code_rules": rules}, "predicates": {"death": {"code": "D"}}},
        ...         "own.yaml": {"predicates": {"icd10_m81": {"code": "MINE"}}},
        ...         "bare.yaml": {"predicates": {}}}
        >>> with yaml_disk(tree) as d:
        ...     print(predicates_for_task(codes, d / "p.yaml", d / "out.yaml").read_text())
        ...     print(predicates_for_task(codes, d / "own.yaml", d / "out.yaml").name)
        ...     print(predicates_for_task(None, d / "bare.yaml", d / "out.yaml").name)
        ...     print(predicates_for_task(codes, d / "bare.yaml", d / "out2.yaml", d / "p.yaml").name)
        metadata:
          code_rules:
            icd10cm:
              regex: ^ICD10CM//({codes})
        predicates:
          death:
            code: D
          icd10_m81:
            code:
              regex: ^ICD10CM//(M81)
        <BLANKLINE>
        own.yaml
        bare.yaml
        out2.yaml
        >>> with yaml_disk(tree) as d:
        ...     predicates_for_task(codes, d / "bare.yaml", d / "out3.yaml")
        Traceback (most recent call last):
            ...
        ValueError: .../bare.yaml neither defines the predicate 'icd10_m81' nor has a code rule for one of its
        vocabularies (icd10cm). Define the predicate there, or add metadata.code_rules.
    """
    if not predicate_codes:
        return predicates_fp
    config = _load(predicates_fp) or {}
    predicates = config.get("predicates") or {}
    missing = [n for n in predicate_codes if n not in predicates]
    if not missing:
        return predicates_fp
    rules = code_rules(config) or (code_rules(_load(fallback_fp)) if fallback_fp else {})
    added = {}
    for name in missing:
        predicate = render_codes(predicate_codes[name], rules)
        if predicate is None:
            raise ValueError(
                f"{predicates_fp} neither defines the predicate {name!r} nor has a code rule for one of its "
                f"vocabularies ({', '.join(predicate_codes[name])}). Define the predicate there, or add "
                "metadata.code_rules."
            )
        added[name] = predicate
    _write(output_fp, dump({**config, "predicates": {**predicates, **added}}))
    return output_fp


def code_rules(predicates_config: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """The code rules of a loaded ``predicates.yaml``."""
    return ((predicates_config or {}).get("metadata") or {}).get("code_rules") or {}


def ci_sample(tasks: dict[str, dict[str, Any]], datasets: list[str]) -> list[str]:
    """The tasks the integration tests cover by default.

    Every task file, and per collection and dataset the first task that supports the dataset, because the
    tasks of a collection differ only in the values of their row.

    Examples:
        >>> from types import SimpleNamespace as N
        >>> def task(collection, *datasets):
        ...     return {"collection": collection, "metadata": N(supported_datasets=list(datasets))}
        >>> tasks = {"t": task(None, "A"), "c/a": task("c", "B"), "c/b": task("c", "A", "B"),
        ...          "c/d": task("c", "A")}
        >>> ci_sample(tasks, ["A", "B"])
        ['t', 'c/a', 'c/b']
        >>> ci_sample(tasks, [])
        ['t']
    """
    keep = {name for name, t in tasks.items() if t["collection"] is None}
    collections = {t["collection"] for t in tasks.values()} - {None}
    for c, d in itertools.product(sorted(collections), datasets):
        keep |= set(
            [n for n, t in tasks.items() if t["collection"] == c and d in t["metadata"].supported_datasets][
                :1
            ]
        )
    return [n for n in tasks if n in keep]


def main() -> None:
    """Writes the tasks of the collections as ordinary task files."""
    parser = argparse.ArgumentParser(
        description="Write the tasks that the templates stand for as task files, to read them or to give "
        "them to tools that expect one file per task."
    )
    parser.add_argument("--output_dir", type=Path, required=True)
    parser.add_argument("--tasks_dir", type=Path, default=Path(__file__).parent)
    parser.add_argument("--collection", help="Only this folder (default: every collection).")
    parser.add_argument("--unlisted", action="store_true", help="Also the rows that are not tasks.")
    args = parser.parse_args()
    n = 0
    for c in find_collections(args.tasks_dir).values():
        if args.collection in (None, c.name):
            for name, config in c.tasks(unlisted=args.unlisted).items():
                _write(args.output_dir / f"{name}.yaml", dump(config))
                n += 1
    print(f"Wrote {n} task files to {args.output_dir}")


if __name__ == "__main__":  # pragma: no cover
    main()
