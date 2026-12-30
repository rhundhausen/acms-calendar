from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from ingest import sources

NOW = datetime(2026, 12, 30, 12, tzinfo=ZoneInfo("America/Boise"))


def pages(mapping):
    """A stand-in for HTTP: returns page text by the end of its URL."""
    def get(url):
        for suffix, text in mapping.items():
            if url.endswith(suffix):
                return text
        raise RuntimeError(f"404 {url}")
    return get


def ics(*events):
    body = "".join(f"BEGIN:VEVENT\n{e.strip()}\nEND:VEVENT\n" for e in events)
    return f"BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:x\n{body}END:VCALENDAR\n".replace("\n", "\r\n")


def google(*events, is_public=lambda url: True):
    return sources.google(lambda url: ics(*events), NOW, is_public)


def test_google_timed_event_is_in_mountain_time():
    [e], _ = google("UID:a@google.com\nSUMMARY:Grand Rounds \nDTSTART:20270202T200000Z\nDTEND:20270202T210000Z\nLOCATION:Boise")
    assert (e["id"], e["title"], e["start"], e["allDay"], e["location"]) == (
        "google-a", "Grand Rounds", "2027-02-02T13:00:00-07:00", False, "Boise")


def test_google_all_day_end_is_inclusive():
    [e], _ = google("UID:a\nSUMMARY:Winter Clinics\nDTSTART;VALUE=DATE:20270225\nDTEND;VALUE=DATE:20270301")
    assert (e["start"], e["end"], e["allDay"]) == ("2027-02-25", "2027-02-28", True)


def test_google_recurring_events_expand_with_distinct_ids_and_exclusions():
    events, _ = google(
        "UID:m\nSUMMARY:M&M Group\nDTSTART;TZID=America/Boise:20200121T180000\n"
        "DTEND;TZID=America/Boise:20200121T190000\nRRULE:FREQ=MONTHLY;BYDAY=3TU\n"
        "EXDATE;TZID=America/Boise:20270216T180000")
    ids = [e["id"] for e in events]
    assert "google-m-20270119" in ids and "google-m-20270216" not in ids
    assert len(ids) == len(set(ids)) > 10


def test_google_cancelled_events_are_skipped():
    events, _ = google("UID:a\nSUMMARY:X\nSTATUS:CANCELLED\nDTSTART:20270202T200000Z\nDTEND:20270202T210000Z")
    assert events == []


def test_google_private_attachments_are_dropped_and_reported():
    event = ("UID:a\nSUMMARY:X\nDTSTART:20270202T200000Z\nDTEND:20270202T210000Z\n"
             "ATTACH;FILENAME=ok.pdf:https://drive.google.com/ok\n"
             "ATTACH;FILENAME=no.pdf:https://drive.google.com/no")
    [e], notices = google(event, is_public=lambda url: url.endswith("ok"))
    assert e["attachments"] == [{"name": "ok.pdf", "url": "https://drive.google.com/ok"}]
    assert "no.pdf" in notices[0]["message"]


IMIS_LIST = '<table><tr><td>1/11/2027</td><td><a href="/ACMS/Contents/Events/Event-Display.aspx?EventKey=ACMS2701BC">x</a></td></tr></table>'
IMIS_DETAIL = """<span id="ctl01_TitleText">The Breakfast Club</span>
<span id="ctl01_DescriptionData">For many physicians</span>
<span id="ctl01_AdditionalInfoHtmlData"><p>More</p></span>
<span id="ctl01_WhenData">{when}<br>Mountain Standard Time</span>
<span id="ctl01_AddressData">Idaho Medical Association
305 W Jefferson Street
Boise   83702</span>"""


def test_imis_event():
    get = pages({"hkey=21a977bf-b0ff-4c99-9907-21462f009e60": IMIS_LIST,
                 "ACMS2701BC": IMIS_DETAIL.format(when="1/11/2027  7:30 AM - 9:00 AM")})
    [e], _ = sources.imis(get, NOW)
    assert e["id"] == "imis-ACMS2701BC"
    assert (e["start"], e["end"]) == ("2027-01-11T07:30:00-07:00", "2027-01-11T09:00:00-07:00")
    assert e["location"] == "Idaho Medical Association, 305 W Jefferson Street, Boise 83702"
    assert e["registrationUrl"].endswith("EventKey=ACMS2701BC")
    assert "For many physicians" in e["descriptionHtml"] and "More" in e["descriptionHtml"]


def test_imis_multi_day_event():
    get = pages({"9e60": IMIS_LIST, "ACMS2701BC": IMIS_DETAIL.format(when="2/25/2027  5:00 PM - 2/28/2027  10:30 AM")})
    [e], _ = sources.imis(get, NOW)
    assert (e["start"], e["end"]) == ("2027-02-25T17:00:00-07:00", "2027-02-28T10:30:00-07:00")


ALPHONSUS = """<p>Note: CME is available only to Trinity Health colleagues and affiliates.</p>
<table><tr><td>Date:</td><td>Times/Location:</td><td>Speaker:</td><td>Title:</td><td>Registration Information:</td></tr>
<tr><td>February 2, 2027</td><td><strong>Live:</strong><br>12:00 p.m. - 1:00 p.m. MST<br><strong>Recorded Viewing:</strong><br>1:00 p.m.- 2:00 p.m. MST<br>Virtual Event-<strong>TEAMS</strong></td>
<td><p>TBA</p><!-- <a href="/p">Nancy Kois, MD</a> --></td><td>Boise Grand Rounds:</td><td>TBA <!-- <a href="https://teams/old">live</a> --></td></tr>
<tr><td>April 16, 2027</td><td>In-person and virtual options.</td><td>Variety of Speakers</td><td>Annual Spring Education Symposium</td><td><a href="https://reg.org/s">Register</a></td></tr></table>"""


def test_alphonsus_uses_live_time_and_ignores_hidden_comments():
    [grand, _], _ = sources.alphonsus(pages({"grand-rounds-cme": ALPHONSUS}), NOW)
    assert grand["title"] == "Saint Alphonsus: Boise Grand Rounds"
    assert grand["start"] == "2027-02-02T12:00:00-07:00"
    assert grand["location"] == "Virtual (Teams)"
    assert grand["registrationUrl"] is None
    assert "Kois" not in grand["descriptionHtml"]
    assert grand["audienceNote"] == "CME is available only to Trinity Health colleagues and affiliates."


def test_alphonsus_event_without_time_is_all_day():
    [_, spring], _ = sources.alphonsus(pages({"grand-rounds-cme": ALPHONSUS}), NOW)
    assert (spring["start"], spring["allDay"], spring["registrationUrl"]) == ("2027-04-16", True, "https://reg.org/s")


def test_alphonsus_page_without_events_table_is_an_error():
    with pytest.raises(ValueError):
        sources.alphonsus(pages({"grand-rounds-cme": "<p>Redesigned</p>"}), NOW)


SL_LIST = """<main><a href="/en/healthier-communities/classes-and-events/concussion-symposium/">x</a>
<a href="/en/healthier-communities/classes-and-events/all-events/?id=1">x</a></main>"""
SL_LD = """<script type="application/ld+json">{"@type":"Event","startDate":"2027-04-17T01:00:00-06:00"}</script>"""


def stlukes(page):
    return sources.stlukes(pages({"provider-classes-and-events/": SL_LIST, "continuing-education/": SL_LIST,
                                  "concussion-symposium/": page}), NOW)


def sl_page(when, description="About it", venue="Central Plaza,\n720 E. Park Blvd.,\nBoise, ID 83712"):
    return (f"<h1>Symposium</h1>{SL_LD}<div><div><h2><span>Next Date &amp; Time</span></h2><div>{when}</div></div></div>"
            f"<div><h2><span>Venue &amp; Location</span></h2><div><span>{venue}</span></div></div>"
            f'<div><div><h2>Description</h2></div></div><div><div data-testid="description"><p>{description}</p></div></div>')


def test_stlukes_uses_visible_time_not_structured_data():
    [e], _ = stlukes(sl_page("<span>Saturday, Apr 17, 2027</span><span>8 a.m.-12:30 p.m.</span>"))
    assert e["id"] == "stlukes-concussion-symposium-20270417"
    assert e["start"] == "2027-04-17T08:00:00-06:00"
    assert e["location"] == "Central Plaza, 720 E. Park Blvd., Boise, ID 83712"
    assert e["descriptionHtml"] == "<p>About it</p>"


def test_stlukes_lists_dated_sessions_when_next_date_is_stale():
    events, _ = stlukes(sl_page("December 2, 2026", "Topic A January 20, 2027: 12-1 p.m. Topic B February 17, 2027: 12-1 p.m."))
    assert [e["start"][:10] for e in events] == ["2027-01-20", "2027-02-17"]


def test_stlukes_online_venue():
    [e], _ = stlukes(sl_page("January 20, 2027", venue="Online"))
    assert e["location"] == "Online"


def test_stlukes_page_without_next_date_uses_headline_date():
    [e], _ = stlukes("<main><h1>Stroke Conference</h1><p>Join us January 28 \u2013 30, 2027! Register now</p></main>")
    assert (e["start"], e["end"]) == ("2027-01-28", "2027-01-30")


def test_stlukes_undated_page_is_reported_not_guessed():
    events, notices = stlukes(sl_page("Every Wednesday, 12-1 p.m."))
    assert events == [] and "Symposium" in notices[0]["message"]


def uidaho(*events):
    return sources.uidaho(lambda url: ics(*events), NOW)


def test_uidaho_event_title_is_cleaned_and_links_to_its_page():
    [e], _ = uidaho("UID:4357\nDTSTART:20270107T190000Z\nDTEND:20270107T200000Z\n"
                    "SUMMARY:ECHO Women&#039;s Health: Early detection - 01/07/2027\n"
                    "DESCRIPTION:https://cme.shamp.uidaho.edu/content/echo-womens")
    assert e["id"] == "uidaho-4357"
    assert e["title"] == "ECHO Women's Health: Early detection"
    assert e["start"] == "2027-01-07T12:00:00-07:00"
    assert e["url"] == e["registrationUrl"] == "https://cme.shamp.uidaho.edu/content/echo-womens"
    assert e["descriptionHtml"] == ""


def test_uidaho_feed_without_events_is_an_error():
    with pytest.raises(ValueError):
        uidaho()
