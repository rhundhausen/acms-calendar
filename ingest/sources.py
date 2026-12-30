"""One reader per event source.

Each returns (events, notices) in the common format. Each takes `get`, a function that
returns the text at a URL, so the readers can be tested without the network. A reader
raises an error when its page no longer looks as expected.
"""
import html as htmllib
import re
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urljoin, urlparse

import icalendar
import recurring_ical_events
from bs4 import BeautifulSoup

from .clean import clean_html, find_registration_url
from .dates import DATE, TIMES, TZ, all_day, span, timed
from .merge import DAYS_AHEAD, DAYS_BACK

GOOGLE_FEED = "https://calendar.google.com/calendar/ical/adacountymedicalsociety%40gmail.com/public/basic.ics"
IMIS_LIST = "https://adamedicalsociety.org/ACMS/ACMS/Contents/Events/Events.aspx?hkey=21a977bf-b0ff-4c99-9907-21462f009e60"
ALPHONSUS_PAGE = "https://www.saintalphonsus.org/grand-rounds-cme"
UIDAHO_FEED = "https://cme.shamp.uidaho.edu/calendar.ics"
STLUKES_EVENTS = "https://stlukesonline.org/en/healthier-communities/classes-and-events/"
STLUKES_LISTS = [STLUKES_EVENTS + "provider-classes-and-events/",
                 "https://stlukesonline.org/en/for-providers/continuing-education/"]


def make_event(source, key, title, when, **fields):
    return {"id": f"{source}-{key}", "source": source, "title": squash(title), **when,
            "location": None, "descriptionHtml": "", "url": None, "registrationUrl": None,
            "audienceNote": None, "attachments": [], **fields}


def notice(source, message):
    return {"source": source, "message": message}


def squash(text):
    return re.sub(r"\s+", " ", text or "").strip()


def text_of(node):
    return squash(node.get_text(" ")) if node else ""


def feed_when(start, end):
    if isinstance(start, datetime):
        return timed(start, end)
    return all_day(start, max(start, end - timedelta(days=1)))  # a feed's end date is the day after


# --- Medical Community Calendar (Google) ---

def google(get, now, is_public):
    calendar = icalendar.Calendar.from_ical(get(GOOGLE_FEED))
    repeating = {str(e["UID"]) for e in calendar.walk("VEVENT") if "RRULE" in e or "RDATE" in e}
    window = (now - timedelta(days=DAYS_BACK), now + timedelta(days=DAYS_AHEAD))
    events, notices = [], []
    for item in recurring_ical_events.of(calendar).between(*window):
        if str(item.get("STATUS", "")).upper() == "CANCELLED":
            continue
        start, when = item.start, feed_when(item.start, item.end)

        uid = str(item["UID"])
        key = uid.removesuffix("@google.com")
        if uid in repeating:
            original = item["RECURRENCE-ID"].dt if "RECURRENCE-ID" in item else start
            if isinstance(original, datetime) and original.tzinfo:
                original = original.astimezone(TZ)
            key += f"-{original:%Y%m%d}"

        title = str(item.get("SUMMARY", ""))
        description = str(item.get("DESCRIPTION", ""))
        attached = item.get("ATTACH", [])
        attachments = []
        for a in attached if isinstance(attached, list) else [attached]:
            name = str(a.params.get("FILENAME", "Attachment"))
            if is_public(str(a)):
                attachments.append({"name": name, "url": str(a)})
            else:
                notices.append(notice("google", f'Attachment "{name}" on "{squash(title)}" '
                                                f'({when["start"][:10]}) does not open for the public, so it was left out.'))
        events.append(make_event(
            "google", key, title, when,
            location=squash(str(item.get("LOCATION", ""))) or None,
            descriptionHtml=clean_html(description),
            registrationUrl=find_registration_url(description),
            attachments=attachments))
    return events, notices


# --- ACMS Events (iMIS) ---

def imis_when(text):
    stamp = r"(\d{1,2}/\d{1,2}/\d{4})"
    clock = r"(\d{1,2}:\d{2} [AP]M)"
    m = re.match(rf"{stamp}(?: {clock})?(?: - (?:{stamp})? ?{clock}?)?", squash(text))
    if not m:
        raise ValueError(f"iMIS date not understood: {text!r}")
    day1, time1, day2, time2 = m.groups()
    day2 = day2 or day1
    day = lambda d: datetime.strptime(d, "%m/%d/%Y").date()
    if not time1:
        return all_day(day(day1), day(day2))
    at = lambda d, t: datetime.strptime(f"{d} {t}", "%m/%d/%Y %I:%M %p")
    return timed(at(day1, time1), at(day2, time2 or time1))


def imis(get, now):
    page = BeautifulSoup(get(IMIS_LIST), "html.parser")
    urls = {}
    for a in page.select('a[href*="EventKey="]'):
        url = urljoin(IMIS_LIST, a["href"])
        urls[parse_qs(urlparse(url).query)["EventKey"][0]] = url
    events = []
    for key, url in urls.items():
        detail = BeautifulSoup(get(url), "html.parser")
        field = lambda name: detail.find(id=re.compile(f"_{name}$"))
        if not field("WhenData"):
            raise ValueError(f"iMIS event {key} has no date; the page may have changed")
        address = field("AddressData")
        lines = [squash(x) for x in re.split(r"[\r\n]+", address.get_text("\n"))] if address else []
        body = "".join(f"<p>{field(n).decode_contents()}</p>" for n in ("DescriptionData", "AdditionalInfoHtmlData") if field(n))
        events.append(make_event(
            "imis", key, text_of(field("TitleText")), imis_when(field("WhenData").get_text(" ")),
            location=", ".join(x for x in lines if x) or None,
            descriptionHtml=clean_html(body, url), url=url, registrationUrl=url))
    return events, []


# --- Saint Alphonsus Grand Rounds ---

def alphonsus(get, now):
    page = BeautifulSoup(get(ALPHONSUS_PAGE), "html.parser")
    table = next((t for t in page.find_all("table") if "Date:" in t.get_text() and "Title:" in t.get_text()), None)
    if not table:
        raise ValueError("Saint Alphonsus events table not found; the page may have changed")
    audience = re.search(r"Note:\s*(CME is available only[^.]*\.)", text_of(page))
    events, notices = [], []
    for row in table.find_all("tr")[1:]:
        cells = row.find_all("td")
        if len(cells) < 5:
            continue
        day, times, speaker, title, registration = map(text_of, cells[:5])
        when = span(f"{day} {times}")  # the live session is listed before the recorded one
        if not when:
            notices.append(notice("alphonsus", f'No usable date for "{title}" ({day or "blank"}).'))
            continue
        name = title.strip(" :") or "Event"
        link = cells[4].find("a", href=True)
        details = [f"<p>{times}</p>"]
        if speaker and speaker.upper() != "TBA":
            details.append(f"<p><strong>Speaker:</strong> {speaker}</p>")
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        events.append(make_event(
            "alphonsus", f"{when['start'][:10].replace('-', '')}-{slug}", f"Saint Alphonsus: {name}", when,
            location="Virtual (Teams)" if re.search(r"virtual event", times, re.I) else None,
            descriptionHtml=clean_html("".join(details)), url=ALPHONSUS_PAGE,
            registrationUrl=urljoin(ALPHONSUS_PAGE, link["href"]) if link else None,
            audienceNote=audience.group(1) if audience else None))
    return events, notices


# --- St. Luke's provider events ---

def stlukes_location(page):
    heading = page.find(lambda t: t.name == "h2" and text_of(t) == "Venue & Location")
    venue = heading.find_next_sibling() if heading else None
    lines = [squash(x).strip(" ,") for x in venue.get_text("\n").splitlines()] if venue else []
    return ", ".join(x for x in lines if x) or None


def stlukes_event(url, html, now):
    page = BeautifulSoup(html, "html.parser")
    title = text_of(page.find("h1")) or url
    main = page.find("main") or page
    text = text_of(main)

    # The hidden structured data has wrong times, so dates come from the visible text.
    today = now.date().isoformat()
    sessions = [span(m.group(0)) for m in re.finditer(rf"{DATE}[:,]?\s*{TIMES}", text, re.I)]
    _, heading, after = text.partition("Next Date & Time")
    listed = span(re.split(r"Venue & Location|Description", after)[0]) if heading else span(text[:300])
    dated = {w["start"]: w for w in sessions + [listed] if w and w["end"][:10] >= today}
    if not dated:
        return [], [notice("stlukes", f'No upcoming date found for "{title}": {url}')]

    body = page.find(attrs={"data-testid": "description"})
    summary = page.find("meta", attrs={"name": "description"})
    description = body.decode_contents() if body else (summary["content"] if summary else "")
    register = page.find("a", href=True, string=re.compile("register", re.I))
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    return [make_event(
        "stlukes", f"{slug}-{when['start'][:10].replace('-', '')}", title, when,
        location=stlukes_location(page), descriptionHtml=clean_html(description, url), url=url,
        registrationUrl=urljoin(url, register["href"]) if register else None)
        for _, when in sorted(dated.items())], []


def stlukes(get, now):
    urls = set()
    for listing in STLUKES_LISTS:
        for a in BeautifulSoup(get(listing), "html.parser").find_all("a", href=True):
            url = urljoin(listing, a["href"]).split("#")[0]
            if url.startswith(STLUKES_EVENTS) and "?" not in url and url not in (STLUKES_EVENTS, *STLUKES_LISTS):
                urls.add(url)
    if not urls:
        raise ValueError("No St. Luke's event links found; the page may have changed")
    events, notices = [], []
    for url in sorted(urls):
        found, notes = stlukes_event(url, get(url), now)
        events += found
        notices += notes
    return events, notices


# --- University of Idaho CME calendar (ECHO Idaho, SW Idaho AHEC and others) ---

def uidaho(get, now):
    calendar = icalendar.Calendar.from_ical(get(UIDAHO_FEED))
    events = []
    for item in calendar.walk("VEVENT"):
        title = re.sub(r"\s+-\s+\d\d/\d\d/\d{4}\s*$", "", htmllib.unescape(str(item.get("SUMMARY", ""))))
        page = re.search(r"https?://\S+", str(item.get("DESCRIPTION", "")))  # the feed gives only a link
        url = page.group(0) if page else None
        events.append(make_event("uidaho", str(item["UID"]), title, feed_when(item.start, item.end),
                                 url=url, registrationUrl=url))
    if not events:
        raise ValueError("University of Idaho feed has no events; it may have changed")
    return events, []
