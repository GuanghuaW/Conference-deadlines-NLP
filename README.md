# Conference deadlines

A one-page site with submission deadlines, conference dates and locations for 50 venues
in NLP, AI, machine learning, vision, multimedia, retrieval and HCI. The dates are
re-checked every Monday.

## How it is put together

| Path | What it is |
| --- | --- |
| `index.html` | The whole page: layout, styles and script. No build step. |
| `data/conferences.json` | Every date on the page. This is the only file the weekly update edits. |
| `UPDATE_GUIDE.md` | The rules for the weekly update: sources, fields, statuses, rolling to the next edition. |
| `CHANGELOG.md` | What changed at each update. |
| `scripts/validate.py` | Checks the data file before a commit (`python3 scripts/validate.py`). |
| `assets/fonts/` | STIX Two Text and Atkinson Hyperlegible Next, both under the SIL Open Font License. |

The page loads `data/conferences.json` in the browser, works out the day counts on the
Anywhere-on-Earth clock, and marks a call closed by itself once its date has passed.

## Publish it with GitHub Pages

1. Push these files to the `main` branch of a public repository.
2. In the repository, open Settings, then Pages.
3. Under "Build and deployment", choose "Deploy from a branch", branch `main`, folder `/ (root)`, and save.

The site appears at `https://<user>.github.io/<repository>/` a minute or two later, and
redeploys after every push.

## Fix a date by hand

Edit the entry in `data/conferences.json` (GitHub's web editor is enough), keep dates as
`YYYY-MM-DD`, and commit. `UPDATE_GUIDE.md` explains each field.

## Preview on your own computer

The page fetches its data file, so open it through a local server rather than by
double-clicking the file:

```
python3 -m http.server 8000
```

Then visit `http://localhost:8000/`.
