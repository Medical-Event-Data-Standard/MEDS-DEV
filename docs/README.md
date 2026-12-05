# Documentation site

The MEDS-DEV documentation site, built with [Zensical](https://zensical.org) in the look of the
[MEDS site](https://medical-event-data-standard.github.io/docs/MEDS-DEV/intro). Everything it needs is in this
folder. The site holds no text of its own: its pages are the repository's markdown files (the root `README.md`,
`CONTRIBUTORS.md`, `templates/` and every `README.md` under `src/MEDS_DEV/`) and an API reference generated from
the docstrings of the `MEDS_DEV` package. Edit those files, not this folder, to change a page.

## Build it

From the repository root:

```bash
pip install -r docs/requirements.txt
python docs/gen_pages.py             # collects the pages into docs/content/
zensical serve -f docs/zensical.toml # http://localhost:8000; or `zensical build` into docs/site/
```

Re-run `gen_pages.py` after editing a markdown file. `docs/content/` and `docs/site/` are generated and not
committed.

## What is here

| Path                          | What it does                                                                      |
| ----------------------------- | --------------------------------------------------------------------------------- |
| `zensical.toml`               | Site configuration: theme, navigation tabs, Markdown extensions, mkdocstrings.    |
| `gen_pages.py`                | Copies the markdown files into `content/`, fixes their links, writes API pages.   |
| `static/SUMMARY.md`           | The top-level navigation; each registry folder's navigation is generated.         |
| `static/stylesheets/meds.css` | The MEDS site's colors, navbar, headings and footer on top of the Zensical theme. |
| `static/assets/`              | The MEDS logos and favicon.                                                       |
| `requirements.txt`            | The packages to build the site.                                                   |

## Deploy it

`.github/workflows/docs.yaml` builds the site in strict mode on every pull request and publishes it to GitHub
Pages on every push to `main`. Pages must be enabled once, with "GitHub Actions" as its source (Settings > Pages).
The output in `docs/site/` is plain static HTML, so any static host works too.
