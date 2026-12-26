"""Collate dataset, task, and model entries and documentation pages into JSON manifests for the website.

The website (https://medical-event-data-standard.github.io) fetches these JSON files at runtime from the
``_web`` orphan branch of this repo:

- ``entities/datasets.json``
- ``entities/tasks.json``
- ``entities/models.json``
- ``entities/docs.json``

(``entities/api.json``, the API reference parsed from docstrings, comes from the sibling ``collate_api``
module, which needs the optional griffe dependency.)

The first three are each a flat record keyed by entity name (relative path from
``src/MEDS_DEV/<datasets|tasks|models>/``), with values shaped like::

    {
        "name": "<relative path>",
        "data": {
            "type": "dataset" | "task" | "model",
            "entity": <contents of dataset.yaml / task yaml / model.yaml>,
            "readme": <README.md text, optional>,
            "refs": <refs.bib text, optional>,
            "requirements": [<requirements.txt entries>, optional],
            "predicates": <predicates.yaml dict, datasets only>,
            "cohort_stats": [<hosted cohort stats files, tasks only; see _hosted_cohort_stats>, optional],
        },
        "children": [<names of nested entities, for category nodes>],
    }

``docs.json`` holds the repo's markdown pages that are not entity READMEs (those are already in the entity
manifests as ``data.readme``): the root ``README.md`` and ``CONTRIBUTORS.md``, the non-empty
``templates/*.md``, and every ``README.md`` under ``src/MEDS_DEV/`` outside ``datasets/``, ``tasks/`` and
``models/``. It is keyed by repo-relative path, sorted, with values shaped like::

    {"path": "<repo-relative path>", "title": "<first '# ' heading, else file stem>", "markdown": "<text>"}

The markdown is verbatim; the website rewrites its links.

This module produces those manifests deterministically from the source tree. See ``parse_tree.ts`` and
``types.ts`` in the website repo for the consumer-side schema.
"""

import argparse
import hashlib
import json
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from omegaconf import OmegaConf

from ..tasks.templates import find_collections

EntityType = Literal["dataset", "task", "model"]

DATASETS_REL_PATH = Path("src/MEDS_DEV/datasets")
TASKS_REL_PATH = Path("src/MEDS_DEV/tasks")
MODELS_REL_PATH = Path("src/MEDS_DEV/models")
PACKAGE_REL_PATH = Path("src/MEDS_DEV")
TEMPLATES_REL_PATH = Path("templates")
# Hosted cohort stats (``MEDS_DEV.results.cohort_stats.COHORT_STATS_DIR_NAME``), listed in ``tasks.json``.
COHORT_STATS_REL_PATH = Path("cohort_stats")

# Top-level markdown pages published in ``docs.json``.
ROOT_DOCS = ("README.md", "CONTRIBUTORS.md")

# Files whose presence in a leaf directory contributes to the ``data`` block.
# Keyed by file name; value is the JSON key used in the output.
LEAF_FILES: dict[str, str] = {
    "README.md": "readme",
    "refs.bib": "refs",
    "predicates.yaml": "predicates",
    "requirements.txt": "requirements",
}


@dataclass
class Node:
    name: str
    data: dict[str, Any] = field(default_factory=dict)
    children: list[str] = field(default_factory=list)


def _read_file(path: Path) -> Any:
    """Read a single file from a leaf directory, dispatching by extension.

    Examples:
        >>> tree = '''
        ... predicates.yaml: {foo: bar}
        ... requirements.txt: |
        ...   numpy==1.21.0
        ...   pandas==2.0.0
        ... README.md: |
        ...   # Title
        ... '''
        >>> with yaml_disk(tree) as d:
        ...     print("predicates:  ", _read_file(d / "predicates.yaml"))
        ...     print("requirements:", _read_file(d / "requirements.txt"))
        ...     print("readme:      ", repr(_read_file(d / "README.md")))
        predicates:   {'foo': 'bar'}
        requirements: ['numpy==1.21.0', 'pandas==2.0.0']
        readme:       '# Title\\n'
    """
    if path.suffix == ".yaml":
        # ``???`` placeholders (Hydra missing values) are valid in MEDS-DEV task configs and must
        # survive serialization. ``to_container`` with ``throw_on_missing=False`` preserves them
        # as the literal string ``"???"``.
        return OmegaConf.to_container(OmegaConf.load(path), resolve=False, throw_on_missing=False)
    if path.suffix == ".txt":
        return [line.strip() for line in path.read_text().splitlines() if line.strip()]
    return path.read_text()


def _read_leaf_dir(leaf_dir: Path, entity_type: EntityType) -> dict[str, Any]:
    """Read the data block for a directory-based leaf (dataset or model).

    The ``<entity_type>.yaml`` file goes under ``entity``; sibling files matching
    ``LEAF_FILES`` go under their mapped keys.

    Examples:
        >>> tree = '''
        ... MIMIC-IV/:
        ...   dataset.yaml: {metadata: {description: foo}}
        ...   README.md: |
        ...     # MIMIC
        ...   requirements.txt: |
        ...     meds==0.3.3
        ... '''
        >>> with yaml_disk(tree) as d:
        ...     data = _read_leaf_dir(d / "MIMIC-IV", "dataset")
        ...     print("type:        ", data["type"])
        ...     print("entity:      ", data["entity"])
        ...     print("readme:      ", repr(data["readme"]))
        ...     print("requirements:", data["requirements"])
        type:         dataset
        entity:       {'metadata': {'description': 'foo'}}
        readme:       '# MIMIC\\n'
        requirements: ['meds==0.3.3']
    """
    data: dict[str, Any] = {"type": entity_type}

    spec_path = leaf_dir / f"{entity_type}.yaml"
    if spec_path.is_file():
        data["entity"] = _read_file(spec_path)

    for fname, key in LEAF_FILES.items():
        sibling = leaf_dir / fname
        if sibling.is_file():
            data[key] = _read_file(sibling)

    return data


def _read_category_dir(category_dir: Path, entity_type: EntityType) -> dict[str, Any]:
    """Read the data block for a category directory.

    Categories carry a ``type`` and (optionally) a ``readme``. They never have an ``entity`` block
    of their own — that's reserved for leaves.

    Examples:
        >>> tree = {
        ...     "abnormal_lab/": {"README.md": "Lab tasks"},
        ...     "empty/": {".gitkeep": ""},
        ... }
        >>> with yaml_disk(tree) as d:
        ...     _read_category_dir(d / "abnormal_lab", "task")
        ...     _read_category_dir(d / "empty", "task")
        {'type': 'task', 'readme': 'Lab tasks'}
        {'type': 'task'}
    """
    data: dict[str, Any] = {"type": entity_type}
    readme = category_dir / "README.md"
    if readme.is_file():
        data["readme"] = readme.read_text()
    return data


def _walk_ancestors(leaf: Path, root: Path) -> Iterator[Path]:
    """Yield each ancestor directory of ``leaf`` up to (not including) ``root``.

    Examples:
        >>> with yaml_disk({"a/b/c/": {".gitkeep": ""}}) as root:
        ...     [str(p.relative_to(root)) for p in _walk_ancestors(root / "a" / "b" / "c", root)]
        ['a/b', 'a']

        Defensive: if ``leaf`` isn't actually under ``root``, the walk stops at the filesystem
        root rather than looping forever:

        >>> ancestors = list(_walk_ancestors(Path("/x/y/z"), Path("/totally/different")))
        >>> ancestors[-1]
        PosixPath('/')
    """
    parent = leaf.parent
    while parent != root:
        yield parent
        if parent == parent.parent:
            # Filesystem root reached without ever finding ``root``. This means the caller passed a
            # leaf that isn't under ``root`` — yield what we've found and stop instead of looping.
            return
        parent = parent.parent


def _add_category_chain(
    nodes: dict[str, Node],
    leaf_path: Path,
    leaf_name: str,
    root: Path,
    entity_type: EntityType,
) -> None:
    """Walk up from a leaf, registering category nodes (those with a README) and linking them as parents.

    Categories without a README are skipped silently — the chain "jumps over" them. This matches the prototype
    behavior and avoids polluting the output with empty intermediate nodes.
    """
    child_name = leaf_name
    for ancestor in _walk_ancestors(leaf_path, root):
        cat_data = _read_category_dir(ancestor, entity_type)
        if "readme" not in cat_data:
            continue
        cat_name = ancestor.relative_to(root).as_posix()
        if cat_name not in nodes:
            nodes[cat_name] = Node(name=cat_name, data=cat_data)
        if child_name not in nodes[cat_name].children:
            nodes[cat_name].children.append(child_name)
        child_name = cat_name


def _collate_dir_leaves(root: Path, entity_type: Literal["dataset", "model"]) -> dict[str, Node]:
    """Collate a tree where each leaf is a directory containing ``<entity_type>.yaml`` (datasets, models).

    Examples:
        >>> tree = '''
        ... MIMIC-IV/:
        ...   dataset.yaml: {metadata: {description: foo}}
        ...   README.md: MIMIC text
        ... MIMIC/:
        ...   README.md: MIMIC family
        ...   III/:
        ...     dataset.yaml: {metadata: {description: bar}}
        ... '''
        >>> with yaml_disk(tree) as root:
        ...     nodes = _collate_dir_leaves(root, "dataset")
        ...     sorted(nodes.keys())
        ['MIMIC', 'MIMIC-IV', 'MIMIC/III']
        >>> nodes["MIMIC/III"].data["entity"]
        {'metadata': {'description': 'bar'}}
        >>> nodes["MIMIC"].children
        ['MIMIC/III']
        >>> nodes["MIMIC"].data["readme"]
        'MIMIC family'
    """
    nodes: dict[str, Node] = {}
    spec_name = f"{entity_type}.yaml"

    leaves = sorted(root.rglob(spec_name))
    for spec_path in leaves:
        leaf_dir = spec_path.parent
        name = leaf_dir.relative_to(root).as_posix()
        nodes[name] = Node(
            name=name,
            data=_read_leaf_dir(leaf_dir, entity_type),
        )
        _add_category_chain(nodes, leaf_dir, name, root, entity_type)

    return nodes


def _collate_task_files(root: Path) -> dict[str, Node]:
    """Collate the task tree where each leaf is a ``*.yaml`` file (not a directory).

    The task name is the relative path with the ``.yaml`` suffix stripped; the file's contents become the
    leaf's ``entity`` block. Category nodes come from ancestor directories that have a ``README.md``.

    Examples:
        >>> tree = '''
        ... mortality/:
        ...   README.md: Mortality tasks
        ...   in_icu/:
        ...     README.md: ICU mortality
        ...     first_24h.yaml: {predicates: {a: b}}
        ... '''
        >>> with yaml_disk(tree) as root:
        ...     nodes = _collate_task_files(root)
        ...     sorted(nodes.keys())
        ['mortality', 'mortality/in_icu', 'mortality/in_icu/first_24h']
        >>> nodes["mortality/in_icu/first_24h"].data["entity"]
        {'predicates': {'a': 'b'}}
        >>> nodes["mortality/in_icu"].children
        ['mortality/in_icu/first_24h']
        >>> nodes["mortality"].children
        ['mortality/in_icu']

        The tasks of a template (``MEDS_DEV.tasks.templates``) share the node of their folder, a category
        that also holds the ``template`` and a line per task under ``collection``:

        >>> tree = {"new/README.md": "New", "new/c/README.md": "By code",
        ...         "new/c/template.yml": {"trigger": "{{ key }}"},
        ...         "new/c/table.yml": {"rows": [{"key": "a", "supported_datasets": ["D"]},
        ...                                      {"key": "b", "status": "NO_DATA"}]}}
        >>> with yaml_disk(tree) as root:
        ...     nodes = _collate_task_files(root)
        >>> nodes["new"].children, nodes["new/c"].children
        (['new/c'], [])
        >>> nodes["new/c"].data["readme"]
        'By code'
        >>> nodes["new/c"].data["collection"]
        {'template': {'trigger': '{{ key }}'}, 'tasks': [{'key': 'a', 'supported_datasets': ['D']}]}
    """
    nodes: dict[str, Node] = {}

    leaves = sorted(root.rglob("*.yaml"))
    for yaml_path in leaves:
        name = yaml_path.relative_to(root).with_suffix("").as_posix()
        nodes[name] = Node(
            name=name,
            data={"type": "task", "entity": _read_file(yaml_path)},
        )
        _add_category_chain(nodes, yaml_path, name, root, "task")

    for name, collection in find_collections(root).items():
        if collection.active:
            data = _read_category_dir(root / name, "task")
            data["collection"] = {"template": collection.template, "tasks": collection.active}
            nodes[name] = Node(name=name, data=data, children=nodes[name].children if name in nodes else [])
            _add_category_chain(nodes, root / name, name, root, "task")

    return nodes


def collate_datasets(repo_dir: Path) -> dict[str, dict[str, Any]]:
    """Collate dataset entries rooted at ``repo_dir / src / MEDS_DEV / datasets``."""
    nodes = _collate_dir_leaves(repo_dir / DATASETS_REL_PATH, "dataset")
    return {k: asdict(v) for k, v in nodes.items()}


def _hosted_cohort_stats(repo_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """The hosted cohort stats files of each task, with their headline counts and freshness.

    Files live at ``cohort_stats/<dataset>/<dataset_version>/<task>.json`` (see ``cohort_stats/README.md``
    and :func:`MEDS_DEV.results.cohort_stats.hosted_stats_fp`), so the task is the path below the version
    folder, the name the submission check looks a file up by. Each entry names the dataset, the dataset
    version as the file records it (the folder name has ``:`` replaced by ``_``), the file's repo-relative
    path, its headline ``counts`` (already rounded and suppressed) and its freshness, as
    ``check_MEDS_cohort_stats`` reports it: ``fresh`` if the file's ``task.config_sha256`` is the sha256 of
    the task YAML now, ``stale`` if the task has changed since, ``no_digest`` if the file records none. Files
    of tasks that no longer exist are left out (the freshness check in CI lists them). Nothing is extracted or
    compared here, so this needs
    neither data nor ``meds_summary_stats``.

    Examples:
        >>> def write_stats(repo, rel, version, sha):
        ...     fp = repo / "cohort_stats" / rel
        ...     fp.parent.mkdir(parents=True, exist_ok=True)
        ...     _ = fp.write_text(json.dumps({
        ...         "dataset": {"dataset_version": version}, "task": {"config_sha256": sha},
        ...         "counts": {"n_samples": 2205, "n_subjects": 1920, "prevalence": 0.0724}}))
        >>> task_rel = "src/MEDS_DEV/tasks/mortality/in_icu/first_24h.yaml"
        >>> with yaml_disk({task_rel: {"predicates": {"x": "y"}}, "cohort_stats/README.md": "docs"}) as repo:
        ...     digest = hashlib.sha256((repo / task_rel).read_bytes()).hexdigest()
        ...     write_stats(repo, "eICU/2.0.1_0.4.0/mortality/in_icu/first_24h.json", "2.0.1:0.4.0", digest)
        ...     write_stats(repo, "MIMIC-IV/3.1_0.4.0/mortality/in_icu/first_24h.json", "3.1:0.4.0", "0" * 64)
        ...     write_stats(repo, "MIMIC-IV/2.2_0.4.0/mortality/in_icu/first_24h.json", "2.2:0.4.0", None)
        ...     write_stats(repo, "MIMIC-IV/3.1_0.4.0/removed/task.json", "3.1:0.4.0", digest)
        ...     hosted = _hosted_cohort_stats(repo)
        >>> list(hosted)
        ['mortality/in_icu/first_24h']
        >>> for entry in hosted["mortality/in_icu/first_24h"]:
        ...     print(entry["dataset"], entry["dataset_version"], entry["status"], entry["path"])
        MIMIC-IV 2.2:0.4.0 no_digest cohort_stats/MIMIC-IV/2.2_0.4.0/mortality/in_icu/first_24h.json
        MIMIC-IV 3.1:0.4.0 stale cohort_stats/MIMIC-IV/3.1_0.4.0/mortality/in_icu/first_24h.json
        eICU 2.0.1:0.4.0 fresh cohort_stats/eICU/2.0.1_0.4.0/mortality/in_icu/first_24h.json
        >>> hosted["mortality/in_icu/first_24h"][2]["counts"]
        {'n_samples': 2205, 'n_subjects': 1920, 'prevalence': 0.0724}

        A repository without a ``cohort_stats`` folder hosts none:

        >>> with yaml_disk({"src/MEDS_DEV/tasks/t.yaml": {"predicates": {}}}) as repo:
        ...     _hosted_cohort_stats(repo)
        {}
    """
    root = repo_dir / COHORT_STATS_REL_PATH
    tasks_dir = repo_dir / TASKS_REL_PATH
    hosted: dict[str, list[dict[str, Any]]] = {}
    if not root.is_dir():
        return hosted
    for fp in sorted(root.glob("*/*/**/*.json")):
        dataset, version_dir, *task_parts = fp.relative_to(root).with_suffix("").parts
        task = "/".join(task_parts)
        task_fp = tasks_dir / f"{task}.yaml"
        if not task_fp.is_file():
            continue
        doc = json.loads(fp.read_text())
        recorded = (doc.get("task") or {}).get("config_sha256")
        if not recorded:
            status = "no_digest"
        elif hashlib.sha256(task_fp.read_bytes()).hexdigest() == recorded:
            status = "fresh"
        else:
            status = "stale"
        hosted.setdefault(task, []).append(
            {
                "dataset": dataset,
                "dataset_version": (doc.get("dataset") or {}).get("dataset_version") or version_dir,
                "path": fp.relative_to(repo_dir).as_posix(),
                "counts": doc.get("counts") or {},
                "status": status,
            }
        )
    return hosted


def collate_tasks(repo_dir: Path) -> dict[str, dict[str, Any]]:
    """Collate task entries rooted at ``repo_dir / src / MEDS_DEV / tasks``.

    A task with hosted cohort stats lists them under ``data.cohort_stats`` (see :func:`_hosted_cohort_stats`);
    the website reads each file from the repository when it shows one.

    Examples:
        >>> tree = {
        ...     "src/MEDS_DEV/tasks/mortality/in_icu/first_24h.yaml": {"predicates": {"x": "y"}},
        ...     "src/MEDS_DEV/tasks/mortality/in_hospital/first_24h.yaml": {"predicates": {"x": "y"}},
        ...     "cohort_stats/eICU/2.0.1_0.4.0/mortality/in_icu/first_24h.json": {"counts": {"n_samples": 5}},
        ... }
        >>> with yaml_disk(tree) as repo:
        ...     tasks = collate_tasks(repo)
        >>> [entry["path"] for entry in tasks["mortality/in_icu/first_24h"]["data"]["cohort_stats"]]
        ['cohort_stats/eICU/2.0.1_0.4.0/mortality/in_icu/first_24h.json']
        >>> "cohort_stats" in tasks["mortality/in_hospital/first_24h"]["data"]
        False
    """
    nodes = _collate_task_files(repo_dir / TASKS_REL_PATH)
    for task, entries in _hosted_cohort_stats(repo_dir).items():
        nodes[task].data["cohort_stats"] = entries
    return {k: asdict(v) for k, v in nodes.items()}


def collate_models(repo_dir: Path) -> dict[str, dict[str, Any]]:
    """Collate model entries rooted at ``repo_dir / src / MEDS_DEV / models``."""
    nodes = _collate_dir_leaves(repo_dir / MODELS_REL_PATH, "model")
    return {k: asdict(v) for k, v in nodes.items()}


def _markdown_title(text: str, fallback: str) -> str:
    """The text of the first ``# `` heading outside fenced code blocks, else ``fallback``.

    Examples:
        >>> _markdown_title("Intro\\n\\n# Title here\\n## Sub", "README")
        'Title here'
        >>> _markdown_title("```bash\\n# a shell comment\\n```\\n# Real", "README")
        'Real'
        >>> _markdown_title("## Only a subheading", "dataset")
        'dataset'
    """
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
        elif not in_fence and line.startswith("# "):
            return line[2:].strip()
    return fallback


def _doc_paths(repo_dir: Path) -> list[Path]:
    """The markdown pages ``docs.json`` publishes, as sorted repo-relative paths.

    These are the root ``README.md`` and ``CONTRIBUTORS.md``, the non-empty ``templates/*.md``, and every
    ``README.md`` under ``src/MEDS_DEV/`` except those in the entity trees (``datasets/``, ``tasks/``,
    ``models/``), whose READMEs the entity manifests already carry.

    Examples:
        >>> tree = {
        ...     "README.md": "# Root",
        ...     "templates/dataset.md": "# Template",
        ...     "templates/task.md": "",
        ...     "src/MEDS_DEV/evaluation/README.md": "# Eval",
        ...     "src/MEDS_DEV/datasets/MIMIC-IV/README.md": "# MIMIC",
        ...     "src/MEDS_DEV/tasks/README.md": "# Tasks",
        ...     "src/MEDS_DEV/models/README.md": "# Models",
        ... }
        >>> with yaml_disk(tree) as repo:
        ...     [p.as_posix() for p in _doc_paths(repo)]
        ['README.md', 'src/MEDS_DEV/evaluation/README.md', 'templates/dataset.md']
    """
    paths = [Path(name) for name in ROOT_DOCS if (repo_dir / name).is_file()]

    templates_dir = repo_dir / TEMPLATES_REL_PATH
    if templates_dir.is_dir():
        paths.extend(
            fp.relative_to(repo_dir)
            for fp in templates_dir.glob("*.md")
            if fp.is_file() and fp.stat().st_size
        )

    package_dir = repo_dir / PACKAGE_REL_PATH
    if package_dir.is_dir():
        entity_dirs = (DATASETS_REL_PATH, TASKS_REL_PATH, MODELS_REL_PATH)
        for fp in package_dir.rglob("README.md"):
            rel = fp.relative_to(repo_dir)
            if not any(rel.is_relative_to(d) for d in entity_dirs):
                paths.append(rel)

    return sorted(paths, key=lambda p: p.as_posix())


def collate_docs(repo_dir: Path) -> dict[str, dict[str, str]]:
    """Collate the repo's non-entity markdown pages, keyed by repo-relative path.

    Examples:
        >>> tree = {
        ...     "CONTRIBUTORS.md": "# Contributors Guide\\n\\nWelcome.\\n",
        ...     "src/MEDS_DEV/results/README.md": "No heading here.\\n",
        ... }
        >>> with yaml_disk(tree) as repo:
        ...     print(json.dumps(collate_docs(repo), indent=2))
        {
          "CONTRIBUTORS.md": {
            "path": "CONTRIBUTORS.md",
            "title": "Contributors Guide",
            "markdown": "# Contributors Guide\\n\\nWelcome.\\n"
          },
          "src/MEDS_DEV/results/README.md": {
            "path": "src/MEDS_DEV/results/README.md",
            "title": "README",
            "markdown": "No heading here.\\n"
          }
        }
    """
    docs: dict[str, dict[str, str]] = {}
    for rel in _doc_paths(repo_dir):
        text = (repo_dir / rel).read_text()
        key = rel.as_posix()
        docs[key] = {"path": key, "title": _markdown_title(text, rel.stem), "markdown": text}
    return docs


def collate_entities(repo_dir: Path, output_dir: Path, do_overwrite: bool = False) -> None:
    """Write ``datasets.json``, ``tasks.json``, ``models.json`` and ``docs.json`` to ``output_dir``.

    Args:
        repo_dir: Path to the MEDS-DEV repository (the directory containing ``src/MEDS_DEV/``).
        output_dir: Directory where the manifests will be written.
        do_overwrite: If ``False`` (default) and any output file already exists, raise.
            If ``True``, overwrite.

    Raises:
        FileNotFoundError: If ``repo_dir`` does not exist.
        NotADirectoryError: If ``repo_dir`` is not a directory.
        IsADirectoryError: If an output target exists as a directory.
        FileExistsError: If an output target exists and ``do_overwrite`` is ``False``.

    Examples:
        >>> tree = '''
        ... repo/:
        ...   src/:
        ...     MEDS_DEV/:
        ...       datasets/:
        ...         MIMIC-IV/:
        ...           dataset.yaml: {metadata: {description: foo}}
        ...       tasks/:
        ...         mortality/:
        ...           in_icu/:
        ...             first_24h.yaml: {predicates: {x: y}}
        ...       models/:
        ...         random_predictor/:
        ...           model.yaml: {metadata: {description: rp}}
        ... '''
        >>> with yaml_disk(tree) as d:
        ...     collate_entities(d / "repo", d / "out", do_overwrite=True)
        ...     print("Directory:")
        ...     print_directory(d / "out")
        ...     print("datasets.json:")
        ...     print(json.dumps(json.loads((d / "out" / "datasets.json").read_text()), indent=2))
        Directory:
        ├── datasets.json
        ├── docs.json
        ├── models.json
        └── tasks.json
        datasets.json:
        {
          "MIMIC-IV": {
            "children": [],
            "data": {
              "entity": {
                "metadata": {
                  "description": "foo"
                }
              },
              "type": "dataset"
            },
            "name": "MIMIC-IV"
          }
        }

    Existing output files without ``do_overwrite=True`` are an error, and so are a non-directory
    repo or a directory at one of the output paths:

        >>> stale = {"repo/.gitkeep": "", "out/datasets.json": "stale"}
        >>> with yaml_disk(stale) as d:
        ...     collate_entities(d / "repo", d / "out", do_overwrite=False)
        Traceback (most recent call last):
            ...
        FileExistsError: Output path ... already exists. Pass do_overwrite=True to replace.
        >>> collate_entities(Path("/nonexistent_path_xyz"), Path("/tmp"))
        Traceback (most recent call last):
            ...
        FileNotFoundError: Repository directory /nonexistent_path_xyz does not exist.
        >>> with yaml_disk({"a.txt": "scalar"}) as d:
        ...     collate_entities(d / "a.txt", d / "out", do_overwrite=True)
        Traceback (most recent call last):
            ...
        NotADirectoryError: Repository path ... is not a directory.
        >>> tree = '''
        ... repo/src/MEDS_DEV/datasets/MIMIC-IV/dataset.yaml: {metadata: {description: foo}}
        ... out/:
        ...   datasets.json/:
        ...     .gitkeep: ""
        ... '''
        >>> with yaml_disk(tree) as d:
        ...     collate_entities(d / "repo", d / "out", do_overwrite=True)
        Traceback (most recent call last):
            ...
        IsADirectoryError: Output path ... is a directory; refusing to write.
    """
    if not repo_dir.exists():
        raise FileNotFoundError(f"Repository directory {repo_dir!s} does not exist.")
    if not repo_dir.is_dir():
        raise NotADirectoryError(f"Repository path {repo_dir!s} is not a directory.")

    output_dir.mkdir(parents=True, exist_ok=True)
    output_names = ("datasets.json", "tasks.json", "models.json", "docs.json")

    # Validate output paths before doing the actual collation work so we fail fast on a stale
    # output dir without walking the source tree first.
    for name in output_names:
        fp = output_dir / name
        if not fp.exists():
            continue
        if fp.is_dir():
            raise IsADirectoryError(f"Output path {fp!s} is a directory; refusing to write.")
        if not do_overwrite:
            raise FileExistsError(f"Output path {fp!s} already exists. Pass do_overwrite=True to replace.")

    payloads = {
        "datasets.json": collate_datasets(repo_dir),
        "tasks.json": collate_tasks(repo_dir),
        "models.json": collate_models(repo_dir),
        "docs.json": collate_docs(repo_dir),
    }
    for name, payload in payloads.items():
        (output_dir / name).write_text(json.dumps(payload, indent=2, sort_keys=True))


def main() -> None:
    parser = argparse.ArgumentParser(description="Collate MEDS-DEV entity manifests for the website.")
    parser.add_argument(
        "--repo_dir",
        type=Path,
        default=Path.cwd(),
        help="Path to the MEDS-DEV repository (default: current directory).",
    )
    parser.add_argument(
        "--output_dir",
        type=Path,
        required=True,
        help="Directory to write datasets.json, tasks.json, models.json, docs.json into.",
    )
    parser.add_argument(
        "--do_overwrite",
        action="store_true",
        help="Overwrite existing manifest files instead of raising.",
    )
    args = parser.parse_args()
    collate_entities(args.repo_dir, args.output_dir, args.do_overwrite)


if __name__ == "__main__":  # pragma: no cover
    main()
