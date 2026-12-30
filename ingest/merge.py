"""Combining sources: matching duplicates, spotting suspect events, limiting dates."""
import re
from datetime import date, timedelta

DAYS_BACK = 90
DAYS_AHEAD = 365

# When sources disagree, the one nearest the event's host wins.
PRIORITY = ["imis", "alphonsus", "stlukes", "uidaho", "google"]
FILLABLE = ["location", "descriptionHtml", "url", "registrationUrl", "audienceNote", "attachments"]
FILLER = set("the a an of and for in on to at with annual acms save date".split())


def rank(event):
    return PRIORITY.index(event["source"]) if event["source"] in PRIORITY else 0


def words(title):
    return {w for w in re.findall(r"[a-z0-9]+", title.lower().replace("'", "").replace("\u2019", ""))
            if w not in FILLER and not w.isdigit()}


def same_event(a, b):
    if a["source"] == b["source"] or a["start"][:10] != b["start"][:10]:
        return False
    x, y = words(a["title"]), words(b["title"])
    shared = len(x & y)
    return shared >= 2 and shared / min(len(x), len(y)) >= 0.75


def merge(events):
    merged, notices = [], []
    for event in sorted(events, key=rank):
        match = next((m for m in merged if event["source"] not in m["alsoIn"] and same_event(m, event)), None)
        if not match:
            merged.append({**event, "alsoIn": []})
            continue
        match["alsoIn"].append(event["source"])
        if not match["allDay"] and not event["allDay"] and match["start"] != event["start"]:
            notices.append({"source": event["source"], "message":
                f'"{match["title"]}" on {match["start"][:10]}: {match["source"]} says it starts at '
                f'{match["start"][11:16]}, {event["source"]} says {event["start"][11:16]}. Used {match["source"]}.'})
        if match["allDay"] and not event["allDay"] and match["end"][:10] == event["end"][:10]:
            match.update({k: event[k] for k in ("start", "end", "allDay")})
        for field in FILLABLE:
            match[field] = match[field] or event[field]
    return merged, notices


def problems(event):
    """Reasons a person should check this event before it is published."""
    found = []
    if not event["title"]:
        found.append("no title")
    if event["end"] < event["start"]:
        found.append("ends before it starts")
    if not event["allDay"] and not "05:00" <= event["start"][11:16] <= "21:59":
        found.append(f"starts at an unlikely time ({event['start'][11:16]})")
    if date.fromisoformat(event["end"][:10]) - date.fromisoformat(event["start"][:10]) > timedelta(days=14):
        found.append("lasts more than two weeks")
    return found


def in_window(event, now):
    first, last = (now.date() + timedelta(days=d) for d in (-DAYS_BACK, DAYS_AHEAD))
    return event["end"][:10] >= first.isoformat() and event["start"][:10] <= last.isoformat()
