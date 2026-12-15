# Change log

Newest first. The weekly update adds a section whenever a date changes.

## 2026-12-15

- The dates now update by themselves. A GitHub Actions workflow runs every Monday and
  copies new and changed dates from the ccf-deadlines list. 42 of the 50 venues are in
  that list; INLG, LREC, AIES, AIED, DocEng, AIME, EDM and NLDB are still updated by hand
  and are marked as such on the page.
- First comparison with that list. Dates that moved:
  - ECAI 2027: papers are due Apr 30, 2027 and abstracts Apr 26 (was Apr 14); decisions Jul 16.
  - ECML PKDD 2027: the research-track call is out, with abstracts due Mar 5 and papers Mar 12, 2027.
  - ICDM 2027: papers are due Jun 6, 2027; the list marks the date as tentative.
  - ICPR 2027: papers are due Mar 8, 2027 after registration by Mar 1 (was Mar 1).
  - FG 2027, MMM 2027 and PAKDD 2027: the list has later deadlines than this page had
    (Oct 30, Aug 30 and Dec 4, 2026). All three calls are closed.
  - EACL 2027: commitment deadline Oct 11, 2026 added.
- Conference dates now give the main-conference days, as the list does. Most venues gained
  a link and a decision date.
- KDD 2027 keeps its second cycle (abstracts Jan 18, papers Jan 25, 2027) from the official
  call, because the list has only the first cycle so far.
- Deadlines that do not end at midnight Anywhere on Earth can now carry their own time and
  zone, and the page counts down to that exact moment.

## 2026-12-10

- First version: 50 conferences with ranks, deadlines, conference dates and locations.
  Dates were checked between Dec 5 and Dec 9, 2026.
- Still unconfirmed at this point: ECML PKDD 2027 dates (the official site shows
  Aug 30–Sep 3, earlier listings showed Sep 20–24), the ICDM 2027 deadline (trackers list
  Jun 6, 2027; no official call found), the ICLR 2027 city, and the EDM 2027 deadlines
  (taken from an event listing).
- `url` is filled in only for venues whose official page was confirmed; the rest are `null`
  and get added as they are verified.
