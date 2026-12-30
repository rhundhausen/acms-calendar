"""Reading dates and times out of page text. All events are in Boise time."""
import re
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Boise")

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
DASH = r"\s*(?:-|\u2013|\u2014|to)\s*"
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
DATE = rf"({MONTH})\s+(\d{{1,2}})(?:{DASH}(?:({MONTH})\s+)?(\d{{1,2}}))?,?\s+(\d{{4}})"
CLOCK = r"(\d{1,2})(?::(\d{2}))?\s*(?:([ap])\.?m\.?)"
CLOCK_START = r"(\d{1,2})(?::(\d{2}))?\s*(?:([ap])\.?m\.?)?"
TIMES = rf"\b{CLOCK_START}{DASH}{CLOCK}"


def parse_dates(text):
    """First "Month D[-D], YYYY" in text as (first day, last day), or None."""
    m = re.search(DATE, text, re.I)
    if not m:
        return None
    month, day, end_month, end_day, year = m.groups()
    number = lambda name: MONTHS.index(name[:3].lower()) + 1
    try:
        first = date(int(year), number(month), int(day))
        last = date(int(year), number(end_month or month), int(end_day or day))
    except ValueError:
        return None
    return first, last


def _clock(hour, minute, half):
    return time(int(hour) % 12 + (12 if half.lower() == "p" else 0), int(minute or 0))


def parse_times(text):
    """First "H[:MM] - H[:MM] am/pm" range in text as (start, end), or None."""
    m = re.search(TIMES, text, re.I)
    if not m:
        return None
    h1, m1, half1, h2, m2, half2 = m.groups()
    try:
        end = _clock(h2, m2, half2)
        start = _clock(h1, m1, half1 or half2)
        if not half1 and start > end:  # "11-1 p.m." starts in the morning
            start = _clock(h1, m1, "a")
    except ValueError:
        return None
    return start, end


def timed(start, end):
    """Event fields for naive or aware datetimes, expressed in Boise time."""
    local = lambda d: d.replace(tzinfo=TZ) if d.tzinfo is None else d.astimezone(TZ)
    return {"start": local(start).isoformat(), "end": local(end).isoformat(), "allDay": False}


def all_day(first, last):
    """Event fields for whole days. The end date is the last day, inclusive."""
    return {"start": first.isoformat(), "end": last.isoformat(), "allDay": True}


def span(text):
    """Event fields for the first date (and time range, if any) in text, or None."""
    days = parse_dates(text)
    if not days:
        return None
    times = parse_times(text)
    if times and days[0] == days[1]:
        return timed(datetime.combine(days[0], times[0]), datetime.combine(days[1], times[1]))
    return all_day(*days)
