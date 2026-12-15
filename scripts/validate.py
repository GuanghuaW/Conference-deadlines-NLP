#!/usr/bin/env python3
"""Check data/conferences.json before committing.

Usage:  python3 scripts/validate.py
Exits with status 1 and a list of problems if anything is wrong.
Uses only the Python standard library.
"""
import datetime
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "conferences.json"
STATE = ROOT / "data" / "sync-state.json"

KEYS = [
    "id", "rank", "short", "name", "ccf", "icore", "edition", "status",
    "abstract_deadline", "deadline", "deadline_note", "commitment_deadline",
    "notification", "start", "end", "dates_text", "location", "url", "notes", "checked", "sync",
]
# A deadline is a plain date (end of that day, Anywhere on Earth) or a local time with its UTC offset.
DEADLINE_KEYS = ["abstract_deadline", "deadline", "commitment_deadline"]
DATE_KEYS = ["notification", "start", "end", "checked"]
STATUSES = {"open", "commitment", "closed", "tba", "none"}
CCF = {None, "A", "B", "C"}
ICORE = {None, "A*", "A", "B", "C"}
EXACT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}[+-]\d{2}:\d{2}")
SYNC = re.compile(r"ccfddl:[A-Za-z0-9_.+-]+/[A-Za-z0-9_.+-]+")


def is_date(value):
    try:
        datetime.date.fromisoformat(value)
        return len(value) == 10
    except (TypeError, ValueError):
        return False


def is_deadline(value):
    if is_date(value):
        return True
    if not isinstance(value, str) or not EXACT.fullmatch(value):
        return False
    try:
        datetime.datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def moment(value):
    """When a deadline passes, in UTC."""
    if len(value) == 10:
        day = datetime.date.fromisoformat(value)
        return datetime.datetime(day.year, day.month, day.day, tzinfo=datetime.timezone.utc) + datetime.timedelta(hours=36)
    return datetime.datetime.fromisoformat(value).astimezone(datetime.timezone.utc)


def main():
    problems = []
    try:
        data = json.loads(DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        print(f"Cannot read {DATA}: {err}")
        return 1

    if not is_date(data.get("last_checked")):
        problems.append("last_checked must be a YYYY-MM-DD date")

    confs = data.get("conferences")
    if not isinstance(confs, list) or not confs:
        print("conferences must be a non-empty list")
        return 1

    seen_ids, seen_ranks = set(), set()
    for i, c in enumerate(confs):
        where = f"#{c.get('rank', '?')} {c.get('short', f'entry {i}')}"
        missing = [k for k in KEYS if k not in c]
        extra = [k for k in c if k not in KEYS]
        if missing:
            problems.append(f"{where}: missing keys {missing}")
            continue
        if extra:
            problems.append(f"{where}: unknown keys {extra}")

        if c["id"] in seen_ids:
            problems.append(f"{where}: duplicate id {c['id']!r}")
        seen_ids.add(c["id"])
        if c["rank"] in seen_ranks:
            problems.append(f"{where}: duplicate rank {c['rank']}")
        seen_ranks.add(c["rank"])

        if c["status"] not in STATUSES:
            problems.append(f"{where}: status {c['status']!r} is not one of {sorted(STATUSES)}")
        if c["ccf"] not in CCF:
            problems.append(f"{where}: ccf {c['ccf']!r} must be A, B, C or null")
        if c["icore"] not in ICORE:
            problems.append(f"{where}: icore {c['icore']!r} must be A*, A, B, C or null")
        if not isinstance(c["edition"], int):
            problems.append(f"{where}: edition must be a year number")
        if not isinstance(c["notes"], str):
            problems.append(f"{where}: notes must be text (use an empty string for none)")
        if c["url"] is not None and not str(c["url"]).startswith("https://"):
            problems.append(f"{where}: url must start with https:// or be null")
        if c["sync"] is not None and not (isinstance(c["sync"], str) and SYNC.fullmatch(c["sync"])):
            problems.append(f"{where}: sync must be null or look like ccfddl:AI/acl")

        for k in DEADLINE_KEYS:
            if c[k] is not None and not is_deadline(c[k]):
                problems.append(f"{where}: {k} = {c[k]!r} is neither YYYY-MM-DD nor YYYY-MM-DDTHH:MM+HH:MM")
        for k in DATE_KEYS:
            if c[k] is not None and not is_date(c[k]):
                problems.append(f"{where}: {k} = {c[k]!r} is not a YYYY-MM-DD date")
        if not is_date(c["checked"]):
            problems.append(f"{where}: checked is required")

        if is_date(c["start"]) and is_date(c["end"]) and c["start"] > c["end"]:
            problems.append(f"{where}: start is after end")
        if (c["start"] is None) != (c["end"] is None):
            problems.append(f"{where}: give both start and end, or neither")
        if is_deadline(c["abstract_deadline"]) and is_deadline(c["deadline"]) \
                and moment(c["abstract_deadline"]) > moment(c["deadline"]):
            problems.append(f"{where}: abstract_deadline is after deadline")

        if c["status"] in {"open", "closed"} and not is_deadline(c["deadline"]):
            problems.append(f"{where}: status {c['status']} needs a deadline")
        if c["status"] == "commitment" and not is_deadline(c["commitment_deadline"]):
            problems.append(f"{where}: status commitment needs a commitment_deadline")
        if c["status"] == "tba" and c["deadline"] is not None:
            problems.append(f"{where}: status tba but a deadline is set (use open or closed)")
        if c["status"] == "none" and any(c[k] for k in ("deadline", "abstract_deadline", "start", "end")):
            problems.append(f"{where}: status none should not carry dates")

    ranks = sorted(seen_ranks)
    if ranks != list(range(1, len(confs) + 1)):
        problems.append("ranks must run 1..N without gaps")

    if STATE.exists():
        try:
            state = json.loads(STATE.read_text(encoding="utf-8"))
            if not isinstance(state.get("entries"), dict):
                problems.append(f"{STATE.name}: 'entries' must be an object")
        except json.JSONDecodeError as err:
            problems.append(f"{STATE.name} is not valid JSON: {err}")

    if problems:
        print(f"{len(problems)} problem(s) in {DATA.name}:")
        for p in problems:
            print(" -", p)
        return 1

    counts = {}
    for c in confs:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    summary = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
    print(f"OK: {len(confs)} conferences ({summary}); last_checked {data['last_checked']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
