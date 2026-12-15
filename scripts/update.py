#!/usr/bin/env python3
"""Weekly update for data/conferences.json.

Reads a local copy of the ccf-deadlines list (https://github.com/ccfddl/ccf-deadlines)
and copies new or changed dates into data/conferences.json:

    python3 scripts/update.py --source PATH_TO_CCF_DEADLINES

Options:
    --dry-run       show what would change, write nothing
    --adopt         record what the source says now without changing any entry
    --today DATE    pretend it is DATE (YYYY-MM-DD); for testing

The rules are explained in UPDATE_GUIDE.md. Needs Python 3.9 or newer and PyYAML.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is missing. Install it with: python3 -m pip install pyyaml")

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "conferences.json"
STATE = ROOT / "data" / "sync-state.json"
CHANGELOG = ROOT / "CHANGELOG.md"

SOURCE_NAME = "ccf-deadlines"
SOURCE_PREFIX = "ccfddl:"
MIN_SOURCE_RECORDS = 100  # the list holds several hundred venues; fewer means a broken download

UTC = dt.timezone.utc
HALF_DAY = dt.timedelta(hours=12)

# Fields the source can set. Everything else in an entry is left alone.
FIELDS = [
    "abstract_deadline", "deadline", "deadline_note", "commitment_deadline", "notification",
    "start", "end", "dates_text", "location", "url",
]
LABELS = {
    "abstract_deadline": "abstract deadline",
    "deadline": "paper deadline",
    "deadline_note": "deadline note",
    "commitment_deadline": "commitment deadline",
    "notification": "decision date",
    "start": "first day",
    "end": "last day",
    "dates_text": "conference dates",
    "location": "location",
    "url": "link",
}
DEADLINE_FIELDS = ("abstract_deadline", "deadline", "commitment_deadline")

MONTHS = {}
for _i, _name in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], 1):
    MONTHS[_name] = _i
    MONTHS[_name[:3]] = _i
MONTHS["sept"] = 9
MONTH_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_RE = "|".join(sorted(MONTHS, key=len, reverse=True))

warnings = []


def warn(message):
    if message not in warnings:
        warnings.append(message)


# ---------------------------------------------------------------- time zones and deadlines

def us_pacific_offset(local):
    """UTC offset of US Pacific Time at a local wall-clock time."""
    march = dt.datetime(local.year, 3, 8)
    dst_start = (march + dt.timedelta(days=(6 - march.weekday()) % 7)).replace(hour=2)
    november = dt.datetime(local.year, 11, 1)
    dst_end = (november + dt.timedelta(days=(6 - november.weekday()) % 7)).replace(hour=2)
    return dt.timedelta(hours=-7 if dst_start <= local < dst_end else -8)


def tz_offset(name, local):
    """UTC offset for a time-zone name used by the source; None when the name is unknown."""
    text = "" if name is None else str(name).strip().upper().replace(" ", "")
    if text in ("", "AOE"):
        return dt.timedelta(hours=-12)
    if text == "PT":
        return us_pacific_offset(local)
    match = re.fullmatch(r"(?:UTC|GMT)(?:([+-])(\d{1,2})(?::?(\d{2}))?)?", text)
    if not match:
        return None
    if not match.group(1):
        return dt.timedelta(0)
    hours, minutes = int(match.group(2)), int(match.group(3) or 0)
    if hours > 14 or minutes > 59:
        return None
    sign = 1 if match.group(1) == "+" else -1
    return sign * dt.timedelta(hours=hours, minutes=minutes)


def parse_local(value):
    """A deadline as the source writes it -> naive local datetime; None for TBD or unreadable."""
    if isinstance(value, dt.datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, dt.date):
        return dt.datetime.combine(value, dt.time(23, 59, 59))
    if not isinstance(value, str):
        return None
    text = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return dt.datetime.strptime(text, fmt)
        except ValueError:
            pass
    try:
        return dt.datetime.combine(dt.date.fromisoformat(text), dt.time(23, 59, 59))
    except ValueError:
        return None


def to_field(value, tzname, where=""):
    """Source deadline -> the form stored in conferences.json.

    A deadline that falls at the end of a day Anywhere on Earth is stored as that plain
    date (YYYY-MM-DD). Any other time keeps its own clock: YYYY-MM-DDTHH:MM+HH:MM.
    """
    local = parse_local(value)
    if local is None:
        return None
    if not 2000 <= local.year <= 2100:
        return None
    offset = tz_offset(tzname, local)
    if offset is None:
        warn(f"{where}: unknown time zone {tzname!r}, read as Anywhere on Earth")
        offset = dt.timedelta(hours=-12)
    aoe = local - offset - HALF_DAY
    if aoe.time() >= dt.time(23, 59):
        return aoe.date().isoformat()
    if aoe.time() == dt.time(0, 0):
        return (aoe.date() - dt.timedelta(days=1)).isoformat()
    minutes = int(offset.total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    hours, rest = divmod(abs(minutes), 60)
    return f"{local:%Y-%m-%dT%H:%M}{sign}{hours:02d}:{rest:02d}"


def to_plain_date(value):
    """Source date or datetime -> YYYY-MM-DD as written, ignoring the clock."""
    local = parse_local(value)
    if local is None or not 2000 <= local.year <= 2100:
        return None
    return local.date().isoformat()


def instant(value):
    """The moment a stored deadline passes, as an aware UTC datetime."""
    if len(value) == 10:
        day = dt.date.fromisoformat(value)
        return dt.datetime(day.year, day.month, day.day, tzinfo=UTC) + dt.timedelta(days=1) + HALF_DAY
    return dt.datetime.fromisoformat(value).astimezone(UTC)


# ---------------------------------------------------------------- conference dates

def clean(value):
    """Tidy a free-text value; None when it is empty or a placeholder."""
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    if not text or text.upper() in ("TBD", "TBA", "N/A", "NA", "NONE", "-", "?", "TO BE ANNOUNCED", "TO BE DETERMINED"):
        return None
    return text


def _date(year, month, day):
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def parse_conf_dates(text, year):
    """'August 20-22, 2027' -> ('2027-08-20', '2027-08-22', None).

    When the wording does not reduce to one plain range, the wording itself is returned as
    the third value and the first two are a best guess (or None).
    """
    raw = clean(text)
    if raw is None:
        return None, None, None
    norm = raw.replace("–", "-").replace("—", "-").replace("−", "-")
    norm = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", norm, flags=re.I)
    norm = re.sub(r"\s+to\s+", " - ", norm, flags=re.I)
    norm = re.sub(r"\s*-\s*", "-", norm)
    norm = re.sub(r"\s*,\s*", ", ", norm)
    norm = re.sub(r"\s+", " ", norm).strip().rstrip(".")
    low = norm.lower()
    mon, day, yr = rf"({MONTH_RE})\.?", r"(\d{1,2})", r"(\d{4})"

    def result(start, end):
        if start is None or end is None or start > end or (end - start).days > 30:
            return None
        if abs(start.year - year) > 1 or abs(end.year - year) > 1:
            return None
        return start.isoformat(), end.isoformat(), None

    out = None
    m = re.fullmatch(rf"{mon} {day}-{day},? {yr}", low)  # August 20-22, 2027
    if m:
        y, mo = int(m.group(4)), MONTHS[m.group(1)]
        out = result(_date(y, mo, int(m.group(2))), _date(y, mo, int(m.group(3))))
    if not out:
        m = re.fullmatch(rf"{mon} {day}-{mon} {day},? {yr}", low)  # August 30-September 3, 2027
        if m:
            y, m1, m2 = int(m.group(5)), MONTHS[m.group(1)], MONTHS[m.group(3)]
            out = result(_date(y - 1 if m1 > m2 else y, m1, int(m.group(2))), _date(y, m2, int(m.group(4))))
    if not out:
        m = re.fullmatch(rf"{mon} {day},? {yr}-{mon} {day},? {yr}", low)  # Dec 30, 2027-Jan 2, 2028
        if m:
            out = result(_date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2))),
                         _date(int(m.group(6)), MONTHS[m.group(4)], int(m.group(5))))
    if not out:
        m = re.fullmatch(rf"{mon} {day},? {yr}", low)  # August 20, 2027
        if m:
            single = _date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
            out = result(single, single)
    if not out:
        m = re.fullmatch(rf"{day}-{day} {mon},? {yr}", low)  # 20-22 August 2027
        if m:
            y, mo = int(m.group(4)), MONTHS[m.group(3)]
            out = result(_date(y, mo, int(m.group(1))), _date(y, mo, int(m.group(2))))
    if not out:
        m = re.fullmatch(rf"{day} {mon}-{day} {mon},? {yr}", low)  # 30 August-3 September 2027
        if m:
            y, m1, m2 = int(m.group(5)), MONTHS[m.group(2)], MONTHS[m.group(4)]
            out = result(_date(y - 1 if m1 > m2 else y, m1, int(m.group(1))), _date(y, m2, int(m.group(3))))
    if out:
        return out

    # Anything else keeps the source's wording; collect every day it names as a best guess.
    years = [int(x) for x in re.findall(r"\b(20\d{2})\b", low)]
    base_year = years[-1] if years else year
    days, month = [], None
    for token in re.findall(rf"\b(?:{MONTH_RE})\b|\b\d{{1,4}}\b", low):
        if token in MONTHS:
            month = MONTHS[token]
        elif month and len(token) <= 2 and 1 <= int(token) <= 31:
            found = _date(base_year, month, int(token))
            if found:
                days.append(found)
    if days:
        guess = result(min(days), max(days))
        if guess:
            return guess[0], guess[1], raw
    return None, None, raw


# ---------------------------------------------------------------- reading the source

def load_source(path):
    """Every venue in a ccf-deadlines checkout, keyed like 'AI/acl'."""
    base = pathlib.Path(path) / "conference"
    if not base.is_dir():
        sys.exit(f"{base} does not exist: --source must point at a copy of the ccf-deadlines repository")
    records = {}
    for file in sorted(base.glob("*/*.yml")):
        try:
            docs = yaml.safe_load(file.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, yaml.YAMLError) as err:
            warn(f"{file.parent.name}/{file.name}: could not be read ({type(err).__name__})")
            continue
        if isinstance(docs, list) and docs and isinstance(docs[0], dict):
            records[f"{file.parent.name}/{file.stem}"] = docs[0]
    if len(records) < MIN_SOURCE_RECORDS:
        sys.exit(f"Only {len(records)} venues found in {base}; expected several hundred. Nothing was changed.")
    return records


def find_record(records, key, entry):
    """The source record for an entry: by its path, or by title if the file was moved."""
    if key in records:
        return records[key]
    stem = key.split("/")[-1].lower()
    for name, rec in records.items():
        if name.split("/")[-1].lower() == stem:
            return rec
    wanted = re.sub(r"[^a-z0-9]", "", entry["short"].lower())
    for rec in records.values():
        if re.sub(r"[^a-z0-9]", "", str(rec.get("title", "")).lower()) == wanted:
            return rec
    return None


def editions_of(record):
    out = {}
    for conf in record.get("confs") or []:
        if isinstance(conf, dict) and isinstance(conf.get("year"), int):
            out[conf["year"]] = conf
    return out


# Lines of a timeline that are not the main paper call. They are skipped when a main call is listed.
SIDE_TRACK = re.compile(
    r"\b(journal track|short papers?|workshops?|demos?|demonstrations?|posters?|tutorials?|"
    r"industr(?:y|ial)|doctoral|late[- ]breaking|special (?:track|session)s?)\b", re.I)


def is_commitment(comment):
    """True for a timeline line that is a commitment deadline for already-reviewed papers."""
    if not comment:
        return False
    first = re.split(r";", comment)[0]
    return bool(re.search(r"commit", first, re.I)) and not re.search(r"submission", first, re.I)


def short_note(comment, index, total):
    """A few words to show under the deadline."""
    note = None
    if comment:
        first = re.split(r"[;(]", comment)[0].strip(" ,.-:")
        if 0 < len(first) <= 36:
            note = first[0].upper() + first[1:]
        if re.search(r"tentative", comment, re.I) and (note is None or "tentative" not in note.lower()):
            note = f"{note}, tentative" if note else "Tentative"
    if note is None and total > 1:
        note = f"Round {index} of {total}"
    return note


def derive(conf, now, where=""):
    """What the source says about one edition, in the shape of a conferences.json entry."""
    tz = conf.get("timezone")
    rounds, commitments = [], []
    for item in conf.get("timeline") or []:
        if not isinstance(item, dict):
            continue
        deadline = to_field(item.get("deadline"), tz, where)
        if deadline is None:
            continue
        comment = clean(item.get("comment"))
        if is_commitment(comment):
            commitments.append(deadline)
            continue
        abstract = to_field(item.get("abstract_deadline"), tz, where)
        if abstract and instant(abstract) > instant(deadline):
            abstract = None
        rounds.append({"deadline": deadline, "abstract": abstract, "comment": comment,
                       "decision": to_plain_date(item.get("decision_deadline"))})
    main = [r for r in rounds if not (r["comment"] and SIDE_TRACK.search(re.split(r";", r["comment"])[0]))]
    if main:
        rounds = main
    rounds.sort(key=lambda r: instant(r["deadline"]))
    commitments.sort(key=instant)

    values = dict.fromkeys(FIELDS)
    if rounds:
        ahead = [r for r in rounds if instant(r["deadline"]) > now]
        chosen = ahead[0] if ahead else rounds[-1]
        values["deadline"] = chosen["deadline"]
        values["abstract_deadline"] = chosen["abstract"]
        values["deadline_note"] = short_note(chosen["comment"], rounds.index(chosen) + 1, len(rounds))
        if chosen["decision"] and chosen["decision"] >= chosen["deadline"][:10]:
            values["notification"] = chosen["decision"]
    if commitments:
        ahead = [c for c in commitments if instant(c) > now]
        values["commitment_deadline"] = ahead[0] if ahead else commitments[-1]

    year = conf.get("year")
    start, end, text = parse_conf_dates(conf.get("date"), year if isinstance(year, int) else now.year)
    if text:
        text = re.sub(r"(?<=\d)\s*-\s*(?=\d)", "\u2013", text)  # 4-6 -> 4–6
    values["start"], values["end"], values["dates_text"] = start, end, text
    values["location"] = clean(conf.get("place"))
    link = clean(conf.get("link"))
    if link and link.startswith("https://") and " " not in link:
        values["url"] = link
    return values


def has_news(conf, now):
    """True when the source states anything concrete about an edition."""
    values = derive(conf, now)
    return any(values[k] for k in ("deadline", "commitment_deadline", "start", "dates_text", "location"))


# ---------------------------------------------------------------- wording

def fmt_date(value):
    day = dt.date.fromisoformat(value[:10])
    return f"{MONTH_ABBR[day.month - 1]} {day.day}, {day.year}"


def fmt_range(start, end):
    a, b = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    if a == b:
        return fmt_date(start)
    if a.year != b.year:
        return f"{fmt_date(start)}–{fmt_date(end)}"
    if a.month == b.month:
        return f"{MONTH_ABBR[a.month - 1]} {a.day}–{b.day}, {b.year}"
    return f"{MONTH_ABBR[a.month - 1]} {a.day}–{MONTH_ABBR[b.month - 1]} {b.day}, {b.year}"


def fmt_value(field, value):
    if value is None:
        return "not announced"
    if field in DEADLINE_FIELDS:
        if len(value) > 10:
            return f"{fmt_date(value)} {value[11:16]} UTC{value[16:]}"
        return fmt_date(value)
    if field in ("notification", "start", "end"):
        return fmt_date(value)
    return str(value)


def describe(entry):
    """One sentence about the edition an entry is leaving."""
    parts = []
    if entry["deadline"]:
        parts.append("deadline " + fmt_date(entry["deadline"]))
    when = entry["dates_text"] or (fmt_range(entry["start"], entry["end"]) if entry["start"] and entry["end"] else None)
    tail = ", ".join(x for x in (when, entry["location"]) if x)
    if tail:
        parts.append(tail)
    if not parts:
        return f"Nothing was announced for {entry['edition']}."
    return f"{entry['edition']} edition: " + "; ".join(parts) + "."


# ---------------------------------------------------------------- the rules

def status_of(entry, now):
    if entry["status"] == "none":
        return "none"
    deadline, commitment = entry["deadline"], entry["commitment_deadline"]
    if deadline and instant(deadline) > now:
        return "open"
    if commitment and instant(commitment) > now:
        return "commitment"
    return "closed" if deadline else "tba"


def conference_over(entry, today):
    if entry["end"]:
        return dt.date.fromisoformat(entry["end"]) < today
    return today.year > entry["edition"]


def next_edition(entry, editions, now, today):
    """The edition an entry should track."""
    current = entry["edition"]
    later = sorted(y for y in editions if y > current and has_news(editions[y], now))
    if entry["status"] == "none":
        if current in editions and has_news(editions[current], now):
            return current
        if later:
            return later[0]
        return current + 1 if today.year > current else current
    if conference_over(entry, today):
        return later[0] if later else current + 1
    if later and status_of(entry, now) == "closed":
        return later[0]
    known = any(entry[k] for k in ("deadline", "commitment_deadline", "start", "dates_text", "location"))
    if later and not known and current not in editions:
        return later[0]  # an empty placeholder for a year the venue skipped
    return current


def roll(entry, year):
    """Point an entry at another edition, keeping one sentence about the one it leaves."""
    note = entry["notes"] if entry["status"] == "none" else describe(entry)
    for field in FIELDS:
        entry[field] = None
    entry["edition"] = year
    entry["status"] = "tba"
    entry["notes"] = note


def tidy(entry):
    """Keep an entry consistent after values moved."""
    if (entry["start"] is None) != (entry["end"] is None):
        entry["start"] = entry["end"] = None
    if entry["start"] and entry["end"] and entry["start"] > entry["end"]:
        entry["start"] = entry["end"] = None
    if entry["abstract_deadline"] and (
            not entry["deadline"] or instant(entry["abstract_deadline"]) > instant(entry["deadline"])):
        entry["abstract_deadline"] = None
    if entry["notification"] and entry["deadline"] and entry["notification"] < entry["deadline"][:10]:
        entry["notification"] = None


def update(data, state, records, now, adopt=False):
    """Apply one weekly update in place. Returns (change lines, report lines)."""
    today = now.date()
    today_iso = today.isoformat()
    changes, synced, waiting, missing, manual = [], [], [], [], []
    entries_state = state.setdefault("entries", {})

    for entry in sorted(data["conferences"], key=lambda c: c["rank"]):
        name = entry["short"]
        key = entry.get("sync")
        record = None
        if key:
            if not str(key).startswith(SOURCE_PREFIX):
                warn(f"{name}: sync value {key!r} is not understood; the entry was left alone")
            else:
                record = find_record(records, str(key)[len(SOURCE_PREFIX):], entry)
                if record is None:
                    missing.append(name)
        else:
            manual.append(name)
        editions = editions_of(record) if record else {}

        if not adopt:
            for _ in range(6):  # catch up if several editions went by
                target = next_edition(entry, editions, now, today)
                if target == entry["edition"]:
                    if entry["status"] == "none" and target in editions and has_news(editions[target], now):
                        entry["status"] = "tba"
                        changes.append(f"{name}: the source now lists a {target} edition.")
                    break
                left = entry["edition"]
                roll(entry, target)
                entries_state.pop(entry["id"], None)
                changes.append(f"{name}: now tracking the {target} edition (was {left}).")

        conf = editions.get(entry["edition"])
        if conf is not None:
            where = f"{name} {entry['edition']}"
            new = derive(conf, now, where)
            seen = entries_state.get(entry["id"])
            old = seen["values"] if seen and seen.get("edition") == entry["edition"] else {}
            if not adopt:
                for field in FIELDS:
                    moved = new[field] != old[field] if field in old else new[field] is not None
                    if moved and entry[field] != new[field]:
                        changes.append(f"{where}: {LABELS[field]} {fmt_value(field, new[field])} "
                                       f"(was {fmt_value(field, entry[field])}).")
                        entry[field] = new[field]
                tidy(entry)
                entry["checked"] = today_iso
            entries_state[entry["id"]] = {"edition": entry["edition"], "values": new}
            synced.append(name)
        elif record is not None and entry["status"] != "none":
            waiting.append(f"{name} {entry['edition']}")

        if not adopt:
            status = status_of(entry, now)
            if status != entry["status"]:
                words = {"open": "open", "commitment": "commitment open", "closed": "closed", "tba": "not announced"}
                changes.append(f"{name} {entry['edition']}: status {words[status]} (was {words.get(entry['status'], entry['status'])}).")
                entry["status"] = status

    if not adopt:
        data["last_checked"] = today_iso
    known = {c["id"] for c in data["conferences"]}
    ordered = {
        "note": "Written by scripts/update.py: what the source said at the last update. Do not edit by hand.",
        "source": f"https://github.com/ccfddl/{SOURCE_NAME}",
        "entries": {key: value for key, value in entries_state.items() if key in known},
    }
    state.clear()
    state.update(ordered)

    report = [f"Read from {SOURCE_NAME}: {len(synced)} of {len(data['conferences'])} venues."]
    if waiting:
        report.append("Edition not in the source yet: " + ", ".join(waiting) + ".")
    if missing:
        report.append("Not found in the source at all: " + ", ".join(missing) + ".")
    if manual:
        report.append("Updated by hand, never touched here except to move on after the conference: " + ", ".join(manual) + ".")
    return changes, report


# ---------------------------------------------------------------- files

def dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def write_changelog(today_iso, changes):
    section = [f"## {today_iso}", ""] + [f"- {line}" for line in changes] + [""]
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines() if CHANGELOG.exists() else ["# Change log", ""]
    at = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    if at < len(lines) and lines[at].strip() == f"## {today_iso}":
        # a second run on the same day adds to that day's section
        end = next((i for i in range(at + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        body = [x for x in lines[at + 1:end] if x.strip()]
        section = [f"## {today_iso}", ""] + body + [f"- {line}" for line in changes if f"- {line}" not in body] + [""]
        lines[at:end] = section
    else:
        if at > 0 and lines[at - 1].strip():
            section = [""] + section
        lines[at:at] = section
    CHANGELOG.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Copy new conference dates from ccf-deadlines into data/conferences.json.")
    parser.add_argument("--source", required=True, help="path to a copy of https://github.com/ccfddl/ccf-deadlines")
    parser.add_argument("--dry-run", action="store_true", help="show what would change, write nothing")
    parser.add_argument("--adopt", action="store_true", help="record what the source says now without changing any entry")
    parser.add_argument("--today", help="pretend it is this date (YYYY-MM-DD)")
    args = parser.parse_args()

    if args.today:
        day = dt.date.fromisoformat(args.today)
        now = dt.datetime(day.year, day.month, day.day, 12, tzinfo=UTC)
    else:
        now = dt.datetime.now(UTC)

    data = json.loads(DATA.read_text(encoding="utf-8"))
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    records = load_source(args.source)

    before = dump(data)
    changes, report = update(data, state, records, now, adopt=args.adopt)
    today_iso = now.date().isoformat()

    out = [f"Weekly update {today_iso}", ""]
    out += [f"- {line}" for line in changes] if changes else ["No date changes."]
    out += [""] + report
    if warnings:
        out += ["", "Warnings:"] + [f"- {w}" for w in warnings]
    print("\n".join(out))

    if args.dry_run:
        print("\nDry run: nothing was written.")
        return 0

    DATA.write_text(dump(data), encoding="utf-8")
    STATE.write_text(dump(state), encoding="utf-8")
    if changes and not args.adopt:
        write_changelog(today_iso, changes)

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("\n".join(["### " + out[0], ""] + out[2:]) + "\n")
    if dump(data) == before and not changes:
        print("\nThe data file is unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
