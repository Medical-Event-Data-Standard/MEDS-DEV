"""Collate an API reference of the ``MEDS_DEV`` package into a JSON file for the MEDS-DEV website.

The website renders ``entities/api.json`` from the ``_web`` branch as the package's API reference. This
module builds it with [griffe](https://mkdocstrings.github.io/griffe/), the library under mkdocstrings: the
package is loaded statically from ``src/`` (never imported) and docstrings are parsed in Google style.

The output has the shape::

    {"package": "MEDS_DEV", "modules": [Module, ...]}

    Module = {"kind": "module", "path": "MEDS_DEV.utils", "file": "src/MEDS_DEV/utils.py",
              "docstring": Docstring | null, "members": [Member, ...]}
    Member = {"kind": "class" | "function" | "attribute", "name": str, "path": "MEDS_DEV.utils.temp_env",
              "lineno": int | null, "endlineno": int | null, "signature": str,
              "docstring": Docstring | null, "members": [Member, ...]}
    Docstring = {"sections": [Section, ...]}
    Section = {"kind": "text", "text": str}
            | {"kind": "parameters" | "other_parameters" | "attributes" | "raises" | "returns" | "yields"
                       | "receives" | "warns",
               "items": [{"name": str | null, "annotation": str | null, "description": str}]}
            | {"kind": "examples", "items": [{"kind": "text" | "code", "text": str}]}
            | {"kind": "admonition", "title": str, "text": str}

``modules`` is sorted by ``path`` and holds the package and its modules down to
``src/MEDS_DEV/<subpackage>/<module>.py``; deeper files (model scripts, dataset folders) are left out.
Members are public (no leading underscore), defined in their module rather than imported, and in source
order; names bound only inside a module-level loop are not attributes. A class's members are its public
methods and attributes; other members have none. Signatures are rendered from the source:
``name(params) -> returns`` for functions (without ``self``/``cls`` for methods), the ``__init__`` (or
dataclass field) parameters for classes, and ``NAME: annotation = value`` for attributes.

griffe is an optional dependency (the ``web`` extra: ``pip install "MEDS_DEV[web]"``), imported lazily so the
benchmark CLIs never need it.
"""

from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import griffe

PACKAGE = "MEDS_DEV"
SRC_REL_PATH = Path("src")
OUTPUT_NAME = "api.json"

# Modules more than this many path parts below ``src/MEDS_DEV/`` (e.g. ``models/cehrbert/train.py``) are
# per-entity scripts, not the package's API, and are left out.
MAX_MODULE_DEPTH = 2

MAX_VALUE_CHARS = 200

ITEM_SECTIONS = {
    "parameters",
    "other_parameters",
    "attributes",
    "raises",
    "returns",
    "yields",
    "receives",
    "warns",
}


def _import_griffe() -> Any:
    """Import griffe, or raise an ``ImportError`` that says how to install it.

    Examples:
        >>> _import_griffe().__name__
        'griffe'
    """
    try:
        import griffe
    except ImportError as e:  # pragma: no cover - depends on the environment
        raise ImportError(
            "Collating the MEDS-DEV API reference needs griffe. Install it with "
            "`pip install 'MEDS_DEV[web]'` (or `pip install griffe`)."
        ) from e
    return griffe


def _str_or_none(value: Any) -> str | None:
    """Render a griffe annotation/expression as a string, mapping ``None`` and ``""`` to ``None``.

    Examples:
        >>> _str_or_none(None) is None, _str_or_none(""), _str_or_none("int")
        (True, None, 'int')
    """
    if value is None:
        return None
    return str(value) or None


def _truncate(text: str, limit: int = MAX_VALUE_CHARS) -> str:
    """Cut ``text`` to at most ``limit`` characters, marking a cut with ``...``.

    Examples:
        >>> _truncate("short")
        'short'
        >>> _truncate("x" * 10, limit=8)
        'xxxxx...'
    """
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _is_public(name: str) -> bool:
    """Whether ``name`` is public (no leading underscore).

    Examples:
        >>> _is_public("temp_env"), _is_public("_private"), _is_public("__init__")
        (True, False, False)
    """
    return not name.startswith("_")


def _section_to_dict(section: griffe.DocstringSection) -> dict[str, Any]:
    """Convert one parsed griffe docstring section into the schema's ``Section`` dict.

    Kinds outside the schema (``deprecated``, ``functions``, ``classes``, ``modules``, type parameters
    and aliases) fall back to an admonition (``deprecated``) or a text section.

    Examples:
        >>> griffe = _import_griffe()
        >>> text = '''Summary line.
        ...
        ... Args:
        ...     x (int): The input.
        ...
        ... Returns:
        ...     The input doubled.
        ...
        ... Raises:
        ...     ValueError: If ``x`` is negative.
        ...
        ... Examples:
        ...     >>> 1 + 1
        ...     2
        ...
        ... Note:
        ...     Be careful.
        ... '''
        >>> sections = griffe.Docstring(text, parser="google").parse()
        >>> for section in sections:
        ...     print(_section_to_dict(section))
        {'kind': 'text', 'text': 'Summary line.'}
        {'kind': 'parameters', 'items': [{'name': 'x', 'annotation': 'int', 'description': 'The input.'}]}
        {'kind': 'returns', 'items': [{'name': None, 'annotation': None, 'description': 'The input doubled.'}]}
        {'kind': 'raises', 'items': [{'name': None, 'annotation': 'ValueError', 'description': 'If ``x`` is negative.'}]}
        {'kind': 'examples', 'items': [{'kind': 'code', 'text': '>>> 1 + 1\\n2'}]}
        {'kind': 'admonition', 'title': 'Note', 'text': 'Be careful.'}
    """  # noqa: E501
    kind = section.kind.value
    value = section.value

    if kind == "text":
        return {"kind": "text", "text": value}

    if kind in ITEM_SECTIONS:
        return {
            "kind": kind,
            "items": [
                {
                    "name": _str_or_none(getattr(item, "name", None)),
                    "annotation": _str_or_none(getattr(item, "annotation", None)),
                    "description": item.description or "",
                }
                for item in value
            ],
        }

    if kind == "examples":
        return {
            "kind": "examples",
            "items": [
                {"kind": "code" if sub_kind.value == "examples" else "text", "text": sub_text}
                for sub_kind, sub_text in value
            ],
        }

    if kind == "admonition":
        return {
            "kind": "admonition",
            "title": section.title or str(value.annotation),
            "text": value.description,
        }

    if kind == "deprecated":
        title = f"Deprecated since {value.version}" if getattr(value, "version", None) else "Deprecated"
        return {"kind": "admonition", "title": title, "text": value.description}

    # Anything else is a list of named items: render it as a markdown list under its title.
    lines = [f"**{section.title or kind.replace('_', ' ').capitalize()}**", ""]
    if isinstance(value, list):
        for item in value:
            name = getattr(item, "name", None) or str(item)
            description = getattr(item, "description", "")
            lines.append(f"- `{name}`: {description}" if description else f"- `{name}`")
    else:
        lines.append(str(value))
    return {"kind": "text", "text": "\n".join(lines)}


def _docstring_to_dict(obj: griffe.Object) -> dict[str, Any] | None:
    """Parse ``obj``'s docstring (Google style) into the schema's ``Docstring`` dict, or ``None``.

    A section that fails to convert is kept as a text section of its raw value.
    """
    if obj.docstring is None:
        return None
    sections = []
    for section in obj.docstring.parse("google"):
        try:
            sections.append(_section_to_dict(section))
        except Exception:  # pragma: no cover - defensive: keep the text rather than fail the whole dump
            sections.append({"kind": "text", "text": str(section.value)})
    return {"sections": sections}


def _format_parameters(parameters: list[griffe.Parameter]) -> str:
    """Render a parameter list the way Python writes it, with ``/`` and ``*`` markers where needed.

    Examples:
        >>> griffe = _import_griffe()
        >>> code = "def f(a, /, b: int = 1, *args: str, c, d: bool = False, **kwargs): ..."
        >>> module = griffe.visit("m", filepath=Path("m.py"), code=code)
        >>> _format_parameters(list(module["f"].parameters))
        'a, /, b: int = 1, *args: str, c, d: bool = False, **kwargs'
        >>> module = griffe.visit("m", filepath=Path("m.py"), code="def f(*, a=None): ...")
        >>> _format_parameters(list(module["f"].parameters))
        '*, a=None'
    """
    parts: list[str] = []
    seen_positional_only = False
    seen_star = False
    for p in parameters:
        kind = p.kind.value if p.kind is not None else "positional or keyword"
        if seen_positional_only and kind != "positional-only":
            parts.append("/")
            seen_positional_only = False
        if kind == "positional-only":
            seen_positional_only = True
        if kind == "keyword-only" and not seen_star:
            parts.append("*")
            seen_star = True

        prefix = {"variadic positional": "*", "variadic keyword": "**"}.get(kind, "")
        if prefix == "*":
            seen_star = True
        text = f"{prefix}{p.name}"
        annotation = _str_or_none(p.annotation)
        if annotation:
            text += f": {annotation}"
        # griffe gives variadic parameters the defaults ``()`` and ``{}``, which Python doesn't write.
        default = None if prefix else _str_or_none(p.default)
        if default is not None:
            text += f" = {default}" if annotation else f"={default}"
        parts.append(text)
    if seen_positional_only:
        parts.append("/")
    return ", ".join(parts)


def _drop_bound_parameter(function: griffe.Function) -> list[griffe.Parameter]:
    """The parameters of ``function``, without the leading ``self``/``cls`` when it is a method."""
    parameters = list(function.parameters)
    is_method = function.parent is not None and function.parent.is_class
    is_bound = is_method and "staticmethod" not in function.labels
    if is_bound and parameters and parameters[0].name in {"self", "cls"}:
        parameters = parameters[1:]
    return parameters


def _function_signature(function: griffe.Function) -> str:
    """Render ``name(params) -> returns`` for a function or method.

    Examples:
        >>> griffe = _import_griffe()
        >>> code = '''
        ... class A:
        ...     def m(self, x: int) -> str: ...
        ...     @classmethod
        ...     def c(cls): ...
        ... def f(cfg: dict, requirements: Path | None = None) -> None: ...
        ... '''
        >>> module = griffe.visit("m", filepath=Path("m.py"), code=code)
        >>> _function_signature(module["f"])
        'f(cfg: dict, requirements: Path | None = None) -> None'
        >>> _function_signature(module["A"]["m"]), _function_signature(module["A"]["c"])
        ('m(x: int) -> str', 'c()')
    """
    signature = f"{function.name}({_format_parameters(_drop_bound_parameter(function))})"
    returns = _str_or_none(function.returns)
    return f"{signature} -> {returns}" if returns else signature


def _class_signature(cls: griffe.Class) -> str:
    """Render ``Name(params)`` from the class's ``__init__`` (or dataclass fields), else just ``Name``.

    Examples:
        >>> griffe = _import_griffe()
        >>> code = '''
        ... from dataclasses import dataclass
        ... @dataclass
        ... class Contact:
        ...     name: str
        ...     email: str | None = None
        ... class Plain:
        ...     pass
        ... class WithInit:
        ...     def __init__(self, a: int):
        ...         self.a = a
        ... '''
        >>> module = griffe.visit("m", filepath=Path("m.py"), code=code)
        >>> griffe.load_extensions("dataclasses").call("on_package", pkg=module)
        >>> for name in ("Contact", "Plain", "WithInit"):
        ...     print(_class_signature(module[name]))
        Contact(name: str, email: str | None = None)
        Plain
        WithInit(a: int)
    """
    init = cls.members.get("__init__")
    if init is None or init.is_alias:
        try:
            init = cls.all_members.get("__init__")
            if init is not None and init.is_alias:
                init = init.final_target
        except Exception:
            # An ``__init__`` inherited from outside the loaded package can't be resolved statically.
            init = None
    if init is None or not init.is_function:
        return cls.name
    return f"{cls.name}({_format_parameters(_drop_bound_parameter(init))})"


def _attribute_signature(attribute: griffe.Attribute) -> str:
    """Render ``NAME: annotation = value`` for an attribute, truncating long values.

    Examples:
        >>> griffe = _import_griffe()
        >>> code = 'A: int = 1\\nB = "x" * 300\\nC: str\\nD = ' + repr("y" * 300)
        >>> module = griffe.visit("m", filepath=Path("m.py"), code=code)
        >>> for name in "ABC":
        ...     print(_attribute_signature(module[name]))
        A: int = 1
        B = 'x' * 300
        C: str
        >>> len(_attribute_signature(module["D"])) == len("D = ") + MAX_VALUE_CHARS
        True
    """
    text = attribute.name
    annotation = _str_or_none(attribute.annotation)
    if annotation:
        text += f": {annotation}"
    value = _str_or_none(attribute.value)
    if value is not None:
        text += f" = {_truncate(value)}"
    return text


def _member_to_dict(obj: griffe.Object) -> dict[str, Any]:
    """Convert a class, function or attribute into the schema's ``Member`` dict."""
    kind = obj.kind.value
    if kind == "class":
        signature = _class_signature(obj)
        members = [_member_to_dict(m) for m in _public_members(obj, ("function", "attribute"))]
    elif kind == "function":
        signature = _function_signature(obj)
        members = []
    else:
        signature = _attribute_signature(obj)
        members = []
    return {
        "kind": kind,
        "name": obj.name,
        "path": obj.path,
        "lineno": obj.lineno or None,
        "endlineno": obj.endlineno or None,
        "signature": signature,
        "docstring": _docstring_to_dict(obj),
        "members": members,
    }


def _public_members(obj: griffe.Object, kinds: tuple[str, ...]) -> list[griffe.Object]:
    """Public members of ``obj`` of the given kinds, defined in it (not imported), in source order."""
    members = [
        m for name, m in obj.members.items() if _is_public(name) and not m.is_alias and m.kind.value in kinds
    ]
    return sorted(members, key=lambda m: (m.lineno is None, m.lineno or 0, m.name))


def _top_level_names(code: str) -> set[str]:
    """Names assigned by a module's own top-level statements, including those under ``if``/``try``/``with``.

    Names bound only inside a top-level ``for`` or ``while`` loop (loop variables and their scratch values)
    are not module attributes in any useful sense, so they are left out.

    Examples:
        >>> code = '''
        ... A = 1
        ... B: int = 2
        ... try:
        ...     C = 3
        ... except ImportError:
        ...     C = None
        ... if True:
        ...     D = 4
        ... for path in []:
        ...     name = path
        ... '''
        >>> sorted(_top_level_names(code))
        ['A', 'B', 'C', 'D']
    """
    names: set[str] = set()

    def visit(statements: list[ast.stmt]) -> None:
        for node in statements:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    names.update(n.id for n in ast.walk(target) if isinstance(n, ast.Name))
            elif isinstance(node, ast.AnnAssign | ast.AugAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
            elif isinstance(node, ast.If):
                visit(node.body)
                visit(node.orelse)
            elif isinstance(node, ast.Try):
                visit(node.body)
                for handler in node.handlers:
                    visit(handler.body)
                visit(node.orelse)
                visit(node.finalbody)
            elif isinstance(node, ast.With):
                visit(node.body)

    visit(ast.parse(code).body)
    return names


def _module_members(module: griffe.Module) -> list[griffe.Object]:
    """The public classes, functions and attributes of ``module``, without top-level loop variables."""
    members = _public_members(module, ("class", "function", "attribute"))
    attribute_names = _top_level_names(Path(module.filepath).read_text())
    return [m for m in members if m.kind.value != "attribute" or m.name in attribute_names]


def _iter_modules(module: griffe.Module) -> list[griffe.Module]:
    """``module`` and all its (non-alias) submodules, recursively."""
    out = [module]
    for m in module.modules.values():
        if not m.is_alias:
            out.extend(_iter_modules(m))
    return out


def _module_file(module: griffe.Module, repo_dir: Path) -> Path:
    """The repo-relative path of ``module``'s source file."""
    return Path(module.filepath).resolve().relative_to(repo_dir)


def collate_api(repo_dir: Path) -> dict[str, Any]:
    """Build the API reference of the ``MEDS_DEV`` package under ``repo_dir / "src"``.

    Args:
        repo_dir: Path to the MEDS-DEV repository (the directory containing ``src/MEDS_DEV/``).

    Returns:
        The ``api.json`` payload: ``{"package": "MEDS_DEV", "modules": [...]}``.

    Raises:
        FileNotFoundError: If ``repo_dir / "src" / "MEDS_DEV"`` does not exist.

    Examples:
        >>> tree = {
        ...     "src/MEDS_DEV/__init__.py": '\"\"\"The package.\"\"\"\\nfrom .utils import helper\\n',
        ...     "src/MEDS_DEV/utils.py": (
        ...         '\"\"\"Utilities.\"\"\"\\n'
        ...         'import os\\n'
        ...         'LIMIT: int = 3\\n'
        ...         'def helper(x: int, y: str = \"a\") -> str:\\n'
        ...         '    \"\"\"Help.\\n\\n    Args:\\n        x: The x.\\n        y: The y.\\n    \"\"\"\\n'
        ...         'def _private(): ...\\n'
        ...     ),
        ...     "src/MEDS_DEV/models/__init__.py": "",
        ...     "src/MEDS_DEV/models/rp/__init__.py": "",
        ...     "src/MEDS_DEV/models/rp/train.py": "def main(): ...\\n",
        ... }
        >>> with yaml_disk(tree) as repo:
        ...     api = collate_api(repo)
        >>> api["package"], [(m["path"], m["file"]) for m in api["modules"]]
        ('MEDS_DEV', [('MEDS_DEV', 'src/MEDS_DEV/__init__.py'),
                      ('MEDS_DEV.models', 'src/MEDS_DEV/models/__init__.py'),
                      ('MEDS_DEV.utils', 'src/MEDS_DEV/utils.py')])
        >>> api["modules"][0]["members"]
        []
        >>> utils = api["modules"][2]
        >>> utils["docstring"]
        {'sections': [{'kind': 'text', 'text': 'Utilities.'}]}
        >>> [(m["kind"], m["signature"]) for m in utils["members"]]
        [('attribute', 'LIMIT: int = 3'), ('function', "helper(x: int, y: str = 'a') -> str")]
        >>> print(json.dumps(utils["members"][1], indent=1))
        {
         "kind": "function",
         "name": "helper",
         "path": "MEDS_DEV.utils.helper",
         "lineno": 4,
         "endlineno": 10,
         "signature": "helper(x: int, y: str = 'a') -> str",
         "docstring": {
          "sections": [
           {
            "kind": "text",
            "text": "Help."
           },
           {
            "kind": "parameters",
            "items": [
             {
              "name": "x",
              "annotation": "int",
              "description": "The x."
             },
             {
              "name": "y",
              "annotation": "str",
              "description": "The y."
             }
            ]
           }
          ]
         },
         "members": []
        }
        >>> collate_api(Path("/nonexistent_path_xyz"))
        Traceback (most recent call last):
            ...
        FileNotFoundError: Package directory /nonexistent_path_xyz/src/MEDS_DEV does not exist.
    """
    griffe = _import_griffe()

    repo_dir = repo_dir.resolve()
    src_dir = repo_dir / SRC_REL_PATH
    package_dir = src_dir / PACKAGE
    if not package_dir.is_dir():
        raise FileNotFoundError(f"Package directory {package_dir!s} does not exist.")

    loader = griffe.GriffeLoader(
        search_paths=[str(src_dir)],
        docstring_parser="google",
        allow_inspection=False,
        extensions=griffe.load_extensions("dataclasses"),
    )
    package = loader.load(PACKAGE, try_relative_path=False)
    if Path(package.filepath).resolve().parent != package_dir:
        raise RuntimeError(f"Loaded {PACKAGE} from {package.filepath}, not from {package_dir}.")

    modules = []
    for module in _iter_modules(package):
        rel_file = _module_file(module, repo_dir)
        if len(rel_file.relative_to(SRC_REL_PATH / PACKAGE).parts) > MAX_MODULE_DEPTH:
            continue
        modules.append(
            {
                "kind": "module",
                "path": module.path,
                "file": rel_file.as_posix(),
                "docstring": _docstring_to_dict(module),
                "members": [_member_to_dict(m) for m in _module_members(module)],
            }
        )
    modules.sort(key=lambda m: m["path"])
    return {"package": PACKAGE, "modules": modules}


def write_api(repo_dir: Path, output_dir: Path, do_overwrite: bool = False) -> Path:
    """Write ``api.json`` for the repository at ``repo_dir`` into ``output_dir``.

    Args:
        repo_dir: Path to the MEDS-DEV repository (the directory containing ``src/MEDS_DEV/``).
        output_dir: Directory where ``api.json`` will be written.
        do_overwrite: If ``False`` (default) and ``api.json`` already exists, raise. If ``True``, overwrite.

    Returns:
        The path of the written file.

    Raises:
        FileNotFoundError: If ``repo_dir`` does not exist.
        NotADirectoryError: If ``repo_dir`` is not a directory.
        IsADirectoryError: If the output target exists as a directory.
        FileExistsError: If the output target exists and ``do_overwrite`` is ``False``.

    Examples:
        >>> tree = {"repo/src/MEDS_DEV/__init__.py": '\"\"\"Pkg.\"\"\"\\n'}
        >>> with yaml_disk(tree) as d:
        ...     out = write_api(d / "repo", d / "out")
        ...     print(out.name, json.loads(out.read_text())["modules"][0]["path"])
        api.json MEDS_DEV

        An existing output without ``do_overwrite=True``, a missing or non-directory repo, or a directory
        at the output path are errors:

        >>> with yaml_disk(tree) as d:
        ...     _ = write_api(d / "repo", d / "out")
        ...     write_api(d / "repo", d / "out")
        Traceback (most recent call last):
            ...
        FileExistsError: Output path ... already exists. Pass do_overwrite=True to replace.
        >>> write_api(Path("/nonexistent_path_xyz"), Path("/tmp"))
        Traceback (most recent call last):
            ...
        FileNotFoundError: Repository directory /nonexistent_path_xyz does not exist.
        >>> with yaml_disk({"a.txt": "scalar"}) as d:
        ...     write_api(d / "a.txt", d / "out", do_overwrite=True)
        Traceback (most recent call last):
            ...
        NotADirectoryError: Repository path ... is not a directory.
        >>> with yaml_disk({"repo/.gitkeep": "", "out/api.json/.gitkeep": ""}) as d:
        ...     write_api(d / "repo", d / "out", do_overwrite=True)
        Traceback (most recent call last):
            ...
        IsADirectoryError: Output path ... is a directory; refusing to write.
    """
    if not repo_dir.exists():
        raise FileNotFoundError(f"Repository directory {repo_dir!s} does not exist.")
    if not repo_dir.is_dir():
        raise NotADirectoryError(f"Repository path {repo_dir!s} is not a directory.")

    fp = output_dir / OUTPUT_NAME
    if fp.is_dir():
        raise IsADirectoryError(f"Output path {fp!s} is a directory; refusing to write.")
    if fp.exists() and not do_overwrite:
        raise FileExistsError(f"Output path {fp!s} already exists. Pass do_overwrite=True to replace.")

    payload = collate_api(repo_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    fp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return fp


def main() -> None:
    parser = argparse.ArgumentParser(description="Collate the MEDS_DEV API reference for the website.")
    parser.add_argument(
        "--repo_dir",
        type=Path,
        default=Path.cwd(),
        help="Path to the MEDS-DEV repository (default: current directory).",
    )
    parser.add_argument("--output_dir", type=Path, required=True, help="Directory to write api.json into.")
    parser.add_argument(
        "--do_overwrite", action="store_true", help="Overwrite an existing api.json instead of raising."
    )
    args = parser.parse_args()
    write_api(args.repo_dir, args.output_dir, args.do_overwrite)


if __name__ == "__main__":  # pragma: no cover
    main()
