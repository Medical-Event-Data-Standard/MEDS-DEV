"""Collect the repository's markdown files and the API reference into `docs/content/` for Zensical.

Usage: python docs/gen_pages.py && zensical build -f docs/zensical.toml

`docs/content/` is rebuilt from scratch on every run and is not committed: it holds `docs/static/` (logos,
style, navigation) and the pages. Markdown files keep their place in the tree, without the `src/MEDS_DEV/`
prefix (`src/MEDS_DEV/tasks/mortality/README.md` becomes `tasks/mortality/`), and their relative links are
rewritten to the new places, or to GitHub for files that are not pages (task YAMLs, scripts). The API
reference has one page per module of the `MEDS_DEV` package, rendered statically by mkdocstrings (nothing is
imported); the model scripts and dataset folders are left out.
"""

import posixpath
import re
import shutil
from pathlib import Path

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
OUT = DOCS / "content"
REPO = "https://github.com/Medical-Event-Data-Standard/MEDS-DEV"
PKG = ROOT / "src" / "MEDS_DEV"

SOURCES = [ROOT / "README.md", ROOT / "CONTRIBUTORS.md", *sorted(ROOT.glob("templates/*.md"))]
SOURCES = [s for s in SOURCES + sorted(PKG.rglob("*.md")) if s.read_text().strip()]


def page_path(src: Path) -> str:
    """The site path of a markdown file: `src/MEDS_DEV/tasks/README.md` -> `tasks/index.md`.

    A README is the index of its folder only when the folder holds other pages; otherwise it is a page of its
    own (`models/retain/README.md` -> `models/retain.md`), so it is not taken for the index of a section.
    """
    if src == ROOT / "CONTRIBUTORS.md":
        return "contributing.md"
    rel = src.relative_to(PKG if src.is_relative_to(PKG) else ROOT)
    if rel.name != "README.md":
        return rel.as_posix()
    has_pages = rel.parent == Path(".") or any(p in SOURCES and p != src for p in src.parent.rglob("*.md"))
    return (rel.with_name("index.md") if has_pages else rel.parent.with_suffix(".md")).as_posix()


PAGES = {src.relative_to(ROOT): page_path(src) for src in SOURCES}
LINK = re.compile(r"(\]\()([^)\s]+)(\))")
# Citation markers like "ICU.[1][2]" are text on GitHub, but Markdown here reads "[1][2]" as a reference link.
CITATIONS = re.compile(r"(?<![\]!\\])\[(\d+)\]\[(\d+)\]")


def rewrite_links(text: str, src: Path, dest: str) -> str:
    """Point the relative links of `src` (shown at `dest`) at the pages they name, or at GitHub."""

    def fix(m: re.Match) -> str:
        target, _, anchor = m[2].partition("#")
        if not target or re.match(r"[a-zA-Z][\w+.-]*:|/", target):
            return m[0]
        rel = Path(posixpath.normpath((src.parent.relative_to(ROOT) / target).as_posix()))
        if page := PAGES.get(rel) or PAGES.get(rel / "README.md"):
            new = posixpath.relpath(page, posixpath.dirname(dest))
        else:
            new = f"{REPO}/{'tree' if (ROOT / rel).is_dir() else 'blob'}/main/{rel.as_posix()}"
        return f"{m[1]}{new}{'#' + anchor if anchor else ''}{m[3]}"

    return CITATIONS.sub(r"[\1]\\[\2]", LINK.sub(fix, text))


def write(path: str, text: str) -> None:
    (OUT / path).parent.mkdir(parents=True, exist_ok=True)
    (OUT / path).write_text(text)


def literate_nav(entries: dict[tuple[str, ...], str]) -> str:
    """A literate-nav list of pages, keyed by their titles from the top (`("MEDS-Tab Model", "Tiny")`)."""
    lines, done = [], set()
    entries = {tuple(k.replace("_", r"\_") for k in keys): path for keys, path in entries.items()}  # __main__
    for keys, path in entries.items():
        for i in range(len(keys) - 1):  # folders without a page of their own
            if keys[: i + 1] not in done and keys[: i + 1] not in entries:
                lines.append(f"{'    ' * i}* {keys[i]}")
                done.add(keys[: i + 1])
        lines.append(f"{'    ' * (len(keys) - 1)}* [{keys[-1]}]({path})")
    return "\n".join(lines) + "\n"


def main() -> None:
    """Rebuild `docs/content/`: the static files, the pages and their navigation."""
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(DOCS / "static", OUT)

    titles, by_dir = {}, {}
    for rel, dest in PAGES.items():
        text = (ROOT / rel).read_text()
        write(dest, rewrite_links(text, ROOT / rel, dest))
        folder = dest.removesuffix("/index.md").removesuffix(".md")
        h1 = re.search(r"^# (.+)$", text, flags=re.M)
        # Datasets go by registry name (a folder nav shows "MIMIC-IV" as "MIMIC IV"); the rest by heading.
        titles[folder] = h1[1] if h1 and not dest.startswith("datasets/") else rel.parent.name
        by_dir[folder] = dest

    # The navigation of each registry folder, titled as above in place of the folder names.
    for section in ("datasets", "models", "tasks"):
        entries = {}
        for d in sorted(d for d in by_dir if d.startswith(f"{section}/")):
            parts = Path(d).relative_to(section).parts
            keys = tuple(
                titles.get(posixpath.join(section, *parts[: i + 1]), parts[i]) for i in range(len(parts))
            )
            entries[keys] = posixpath.relpath(by_dir[d], section)
        head = f"* [{titles[section]}](index.md)\n" if section in titles else ""
        write(f"{section}/SUMMARY.md", head + literate_nav(entries))

    entries = {}
    for path in sorted(PKG.rglob("*.py")):
        rel = path.relative_to(PKG.parent).with_suffix("")
        if (
            len(rel.parts) > 3
        ):  # model scripts and dataset folders (e.g. models/cehrbert/*.py) are not the API
            continue
        parts = rel.parts[:-1] if rel.name == "__init__" else rel.parts
        doc = Path(*parts[1:], "index.md").as_posix()
        entries[parts[1:] or parts] = doc  # the package page is the index of the API reference
        write(f"api/{doc}", f"::: {'.'.join(parts)}\n")
    write("api/SUMMARY.md", literate_nav(entries))


if __name__ == "__main__":
    main()
