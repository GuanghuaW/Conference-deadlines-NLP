# How the weekly update works

Every Monday the dates in `data/conferences.json` are re-checked against each venue's
official pages and the file is committed again. The page reads that file directly, so a
pushed change is live as soon as GitHub Pages redeploys. This guide is the full set of
rules for whoever (or whatever) does the update.

## Each Monday

1. Read `data/conferences.json`.
2. For every conference, look up the tracked edition (the `edition` year):
   paper deadline, abstract or registration deadline, commitment deadline (ACL Rolling
   Review venues), notification date, conference dates, city, and the page that states them.
3. Change only the fields whose facts changed. Set `checked` to today's date on every
   entry you looked at, and `last_checked` at the top of the file.
4. Run `python3 scripts/validate.py` and fix anything it reports.
5. Add a section to `CHANGELOG.md` (newest first), then commit both files to `main` with
   the message `Weekly update YYYY-MM-DD` and push.

If nothing changed, still update `checked` and `last_checked`, and write
`No date changes.` in the change log so the page shows it was looked at.

## Which source to trust

Use the first one that states the date:

1. The conference's own site or official call for papers.
2. The organising society's page (ACL portal, ACM, IEEE, AAAI) or the EasyChair/OpenReview call.
3. Deadline trackers and event listings.

A date that only a tracker or listing gives is not confirmed. Keep `status` at `tba`,
leave `deadline` empty, and mention the tracker date in `notes`
("Trackers list Jun 6, 2027; not confirmed on an official call").
If two sources disagree, keep the official one and say so in `notes` and in the change log.

## Fields

| Field | Meaning |
| --- | --- |
| `id`, `rank`, `short`, `name` | Fixed. `rank` is the order of the list (1 to 50). |
| `ccf`, `icore` | CCF 2026 and ICORE 2026 ranks, or `null`. Change only when those lists are revised. |
| `edition` | The year of the edition this entry tracks. |
| `status` | `open`, `commitment`, `closed`, `tba` or `none` (see below). |
| `abstract_deadline` | Abstract or paper-registration deadline, if the venue has one. |
| `deadline` | Full-paper deadline. For ACL Rolling Review venues, the ARR cycle date. |
| `deadline_note` | A few words shown under the date: `ARR cycle`, `Second cycle`, `Round 2`, `Tentative`. |
| `commitment_deadline` | Last day to commit ARR-reviewed papers to the venue. |
| `notification` | Decision date. |
| `start`, `end` | First and last day of the conference. Give both or neither. |
| `dates_text` | Shown instead of `start`–`end` when the dates need words: `Early Nov 2027 (tentative)`. |
| `location` | City and country, or `Virtual`. Add `(tentative)` or `(unconfirmed)` when it is. |
| `url` | The official page that states the dates (`https://` only), or `null`. Fill it in when you find it. |
| `notes` | Two or three sentences a submitter needs: fees, page limits, in-person rules, last edition's dates when this one is unannounced. |
| `checked` | The day this entry was last verified. |

All dates are `YYYY-MM-DD` and are read as end of day Anywhere on Earth (UTC-12).
If a venue uses another time zone, keep its date and say so in `notes`.

## Status

- `open`: the deadline is announced and still ahead.
- `commitment`: the ARR cycle has closed but the venue's commitment deadline is still ahead.
- `closed`: the deadline for the tracked edition has passed.
- `tba`: no official deadline yet for the tracked edition.
- `none`: the venue holds no edition in the tracked year (biennial venues in their off year).

The page flips `open` and `commitment` to closed by itself once the date passes, but the
file should still be corrected at the next update.

## Moving to the next edition

Every entry follows its venue from one edition to the next, year after year; nothing on
the page is tied to a particular year. Switch an entry to the next edition when any of
these is true:

- the tracked edition's conference has ended;
- its deadline has passed and the next edition's deadline or dates are officially announced;
- its `status` is `none` (no edition in the tracked year) and anything about the next
  edition is officially announced: dates, city or call. Biennial venues skip straight to
  the year they are next held.

Then set `edition` to the new year, fill in what is known, set every unknown date to
`null`, set `status` to `open` or `tba`, and keep one sentence about the edition you are
leaving in `notes` ("2027 edition: deadline Jan 4, 2027; Aug 17–22, 2027, Kyoto, Japan.").

## What does not belong in this repository

Only public facts about the venues. No personal, group or project information, and no
opinions about which venue to choose.

## Change log format

```
## 2026-12-14

- ACL: commitment deadline announced (Feb 20, 2027).
- ICDM: official call posted; deadline Jun 6, 2027 confirmed, status open.
- Checked all 50; no other changes.
```
