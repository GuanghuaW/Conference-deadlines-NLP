# How the weekly update works

Every Monday a GitHub Actions workflow (`.github/workflows/weekly-update.yml`) runs
`scripts/update.py`. The script reads the community-maintained
[ccf-deadlines](https://github.com/ccfddl/ccf-deadlines) list and copies new and changed
dates into `data/conferences.json`. The workflow then checks the file, commits it and asks
GitHub Pages to rebuild the site. Nobody has to start it, and it uses no outside service.

## Each Monday

1. The workflow starts at 09:17 UTC. GitHub can be a few hours late when it is busy.
2. It downloads this repository and the current ccf-deadlines list.
3. `scripts/update.py` applies the rules below. It always sets `last_checked` to the day
   of the run, so the page shows that the job ran even when no date moved.
4. `scripts/validate.py` checks the result. If it finds a problem, the run stops and
   nothing is published.
5. The workflow commits `data/conferences.json`, `data/sync-state.json` and, when a date
   changed, `CHANGELOG.md`. The commit is named `Weekly update YYYY-MM-DD`.

To run it at any other time, open the Actions tab, choose "Weekly update" and press
"Run workflow". Each run's page has a summary of what changed.

## Where the dates come from

An entry whose `sync` value looks like `ccfddl:AI/acl` follows the file
`conference/AI/acl.yml` in ccf-deadlines. Volunteers keep that list current, and it is
usually right, but it is not the venue's own page: confirm a date on the official site
before planning around it.

An entry whose `sync` is `null` is not in that list. The page marks it "Updated by hand"
with the day it was last checked, and its dates change only when someone edits them. If
ccf-deadlines adds the venue later, set `sync` to its file and it joins the weekly update.

## What the script changes

For an entry that follows ccf-deadlines, the script compares what the list says now with
what it said at the last update (kept in `data/sync-state.json`):

- **The list changed a value** (a deadline moved, a city was announced): the new value
  replaces the one in the entry.
- **The list did not change a value**: the entry is left alone. This is why a correction
  made by hand stays until the list itself says something new about that field.
- **The list covers an edition for the first time**: every value it gives is taken;
  anything it does not give keeps what the entry had.

The script only sets these fields: `abstract_deadline`, `deadline`, `deadline_note`,
`commitment_deadline`, `notification`, `start`, `end`, `dates_text`, `location`, `url`,
plus `status`, `edition`, `checked` and `last_checked`. It never edits `notes`, except to
replace them when an entry moves to its next edition.

How a venue's timeline in the list becomes one deadline on the page:

- With several rounds or cycles, the page shows the next one that is still open, and
  the last one once all have passed.
- A line whose comment says it is a commitment deadline becomes `commitment_deadline`.
- Side tracks (journal track, short papers, workshops, demos, posters, tutorials,
  industry track, doctoral consortium) are skipped when the list also has a main call.
- The decision date of the round shown becomes `notification`.

## Status

The script works out `status` from the dates on every run:

- `open`: the paper deadline is still ahead.
- `commitment`: the paper deadline has passed but the commitment deadline is still ahead.
- `closed`: the deadlines for the tracked edition have passed.
- `tba`: no deadline is known for the tracked edition.
- `none`: the venue holds no edition in the tracked year (biennial venues in their off
  year). Only set by hand; it ends when the entry moves on.

Between two updates the page moves an entry from open to commitment or closed by itself
once the moment passes.

## Moving to the next edition

Nothing on the page is tied to a particular year. An entry moves to its next edition when:

- the tracked edition's conference has ended;
- or its call has closed and the list already says something about a later edition;
- or its status is `none` and the list shows an edition, or the year is over;
- or nothing was ever announced for the tracked year and that year is over;
- or nothing is known for the tracked year, the list does not have that year, and it
  shows a later edition (a biennial venue's off year).

It moves to the next edition the list has, or to the following year when the list has
none yet. All dates are cleared, the status becomes `tba`, and `notes` becomes one
sentence about the edition left behind ("2027 edition: deadline Jan 4, 2027; Aug 20–22,
2027, Kyoto, Japan."). This also happens to entries updated by hand, so the page never
keeps showing a conference that is over.

## Fields

| Field | Meaning |
| --- | --- |
| `id`, `rank`, `short`, `name` | Fixed. `rank` is the order of the list (1 to 50). |
| `ccf`, `icore` | CCF 2026 and ICORE 2026 ranks, or `null`. Change only when those lists are revised. |
| `edition` | The year of the edition this entry tracks. |
| `status` | `open`, `commitment`, `closed`, `tba` or `none` (see above). |
| `abstract_deadline` | Abstract or paper-registration deadline, if the venue has one. |
| `deadline` | Full-paper deadline. For ACL Rolling Review venues, the ARR cycle date. |
| `deadline_note` | A few words shown under the date: `ARR Submission`, `Second round`, `Tentative`. |
| `commitment_deadline` | Last day to commit ARR-reviewed papers to the venue. |
| `notification` | Decision date. |
| `start`, `end` | First and last day of the conference. Give both or neither. |
| `dates_text` | Shown instead of `start`–`end` when the dates need words: `May 9–14 (in-person) and 6–7 (virtual), 2027`. |
| `location` | City and country, or `Online`. |
| `url` | The venue's page (`https://` only), or `null`. |
| `notes` | Two or three sentences a submitter needs: fees, page limits, in-person rules. Write only what stays true while the dates change. |
| `checked` | The day this entry was last compared with the list, or last checked by hand. |
| `sync` | `ccfddl:<folder>/<file>` to follow that file in ccf-deadlines, or `null` for an entry updated by hand. |

The three deadline fields take one of two forms:

- `2027-01-04`: the deadline is the end of that day Anywhere on Earth (UTC-12).
- `2027-03-05T14:00-08:00`: the deadline has its own clock, here 14:00 at UTC-8. The page
  shows the time and zone under the date and counts down to that exact moment.

`notification`, `start`, `end` and `checked` are plain `YYYY-MM-DD` dates.

## Editing an entry by hand

Open `data/conferences.json` on GitHub, press the pencil, change the values and commit.
The page shows the change after GitHub Pages rebuilds, a minute or two later.

- For an entry with `sync: null`, also set `checked` to the day you looked.
- For an entry that follows ccf-deadlines, your value stays until the list changes that
  field. To take an entry out of the weekly update altogether, set its `sync` to `null`.
- Do not edit `data/sync-state.json`.

`python3 scripts/validate.py` checks the file if you have Python at hand. The Monday
job runs the same check.

## If the updates stop

- **A run failed.** GitHub normally emails the person who added the workflow. Open the
  Actions tab and read the failed step. The usual cause is a hand edit that `scripts/validate.py` rejects; fix
  the entry and press "Run workflow".
- **The workflow was switched off.** GitHub disables scheduled workflows in a public
  repository after 60 days without activity. The weekly commit counts as activity, so
  this should not happen while the job runs, but if the Actions tab shows the workflow as
  disabled, press "Enable workflow".
- **The page did not change after a successful run.** Check under Settings, Pages that the
  site is still built from the `main` branch, then press "Run workflow" again.

## What does not belong in this repository

Only public facts about the venues. No personal, group or project information, and no
opinions about which venue to choose.

## Change log format

The script writes a section only when a date changed:

```
## 2026-12-21

- ICME 2027: paper deadline Jan 6, 2027 (was Dec 30, 2026).
- WACV: now tracking the 2028 edition (was 2027).
```
