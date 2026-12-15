# Conference deadlines

A one-page site with submission deadlines, conference dates and locations for 50 venues
in NLP, AI, machine learning, vision, multimedia, retrieval and HCI.

The dates update by themselves. Every Monday a GitHub Actions workflow copies new and
changed dates from the community-maintained
[ccf-deadlines](https://github.com/ccfddl/ccf-deadlines) list, commits them and asks
GitHub Pages to rebuild the site. No other service, account or secret is involved.

## How it is put together

| Path | What it is |
| --- | --- |
| `index.html` | The whole page: layout, styles and script. No build step. |
| `data/conferences.json` | Every date on the page. |
| `data/sync-state.json` | What ccf-deadlines said at the last update. Written by the update script; do not edit it. |
| `.github/workflows/weekly-update.yml` | The Monday job. It also adds a "Run workflow" button on the Actions tab. |
| `scripts/update.py` | Copies new dates from a local copy of ccf-deadlines into the data file. |
| `scripts/validate.py` | Checks the data file. The Monday job stops without publishing if this fails. |
| `UPDATE_GUIDE.md` | How the update decides what to change, and how to edit an entry by hand. |
| `CHANGELOG.md` | Every date that changed, newest first. |
| `assets/fonts/` | STIX Two Text and Atkinson Hyperlegible Next, both under the SIL Open Font License. |

The page loads `data/conferences.json` in the browser, counts the days to each deadline,
and marks a call closed by itself once its date has passed.

## Publish it with GitHub Pages

1. Push these files to the `main` branch of a public repository. The `.github` folder
   has to be included, or the Monday job does not exist.
2. In the repository, open Settings, then Pages.
3. Under "Build and deployment", choose "Deploy from a branch", branch `main`, folder `/ (root)`, and save.

The site appears at `https://<user>.github.io/<repository>/` a minute or two later.

## Check that the Monday job works

Open the Actions tab, choose "Weekly update" on the left, and press "Run workflow".
A run takes a minute or two. Its summary lists what changed, and the page then shows
today's date after "Last update".

GitHub starts scheduled jobs late when it is busy, sometimes by a few hours. When a run
fails, it normally emails the person who added the workflow.

## Fix a date by hand

Edit the entry in `data/conferences.json` (GitHub's web editor is enough) and commit.
A hand edit stays until ccf-deadlines changes that same field. `UPDATE_GUIDE.md`
explains each field.

## Preview or update on your own computer

The page fetches its data file, so open it through a local server rather than by
double-clicking the file:

```
python3 -m http.server 8000
```

Then visit `http://localhost:8000/`. To run the update yourself (needs PyYAML):

```
git clone --depth 1 https://github.com/ccfddl/ccf-deadlines.git ../ccf-deadlines
python3 scripts/update.py --source ../ccf-deadlines --dry-run
```

Leave out `--dry-run` to write the changes.

## Credit

Dates come from [ccf-deadlines](https://github.com/ccfddl/ccf-deadlines) (MIT licence).
Confirm a date on the venue's own site before you plan around it.
