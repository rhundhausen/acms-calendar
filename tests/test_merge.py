from datetime import datetime
from zoneinfo import ZoneInfo

from ingest.merge import in_window, merge, problems, same_event

NOW = datetime(2026, 12, 30, 12, tzinfo=ZoneInfo("America/Boise"))


def ev(source, title, start="2027-02-02T12:00:00-07:00", end="2027-02-02T13:00:00-07:00", **extra):
    return {"id": f"{source}-{title}", "source": source, "title": title, "start": start, "end": end,
            "allDay": len(start) == 10, "location": None, "descriptionHtml": "", "url": None,
            "registrationUrl": None, "audienceNote": None, "attachments": [], **extra}


def test_real_duplicate_titles_match():
    for a, b in [("ACMS Breakfast Club", "The Breakfast Club - Will Your Life After Clinical Practice Be the Best?"),
                 ("ACMS Winter Clinics", "2027 ACMS Winter Clinics"),
                 ("Saint Alphonsus Grand Rounds", "Saint Alphonsus: Boise Grand Rounds"),
                 ("SAVE THE DATE: Saint Alphonsus Annual Spring Education Symposium",
                  "Saint Alphonsus: Annual Spring Education Symposium")]:
        assert same_event(ev("google", a), ev("other", b)), (a, b)


def test_different_hospitals_grand_rounds_do_not_match():
    assert not same_event(ev("google", "Boise VAMC Grand Rounds - HIV in Primary Care"),
                          ev("alphonsus", "Saint Alphonsus: Boise Grand Rounds"))


def test_same_title_on_different_days_does_not_match():
    assert not same_event(ev("google", "Grand Rounds"), ev("x", "Grand Rounds", start="2027-02-03T12:00:00-07:00"))


def test_events_from_one_source_are_never_merged():
    events, _ = merge([ev("google", "Grand Rounds A B"), ev("google", "Grand Rounds A B", id="google-2")])
    assert len(events) == 2


def test_host_source_wins_and_gaps_are_filled_from_the_other():
    [e], _ = merge([ev("google", "ACMS Breakfast Club", location="Boise", attachments=[{"name": "f", "url": "u"}]),
                    ev("imis", "The Breakfast Club", registrationUrl="https://r")])
    assert (e["source"], e["title"], e["location"], e["alsoIn"]) == ("imis", "The Breakfast Club", "Boise", ["google"])
    assert e["registrationUrl"] == "https://r" and len(e["attachments"]) == 1


def test_time_conflict_is_reported():
    _, notices = merge([ev("google", "Saint Alphonsus Grand Rounds", start="2027-02-02T13:00:00-07:00"),
                        ev("alphonsus", "Saint Alphonsus: Boise Grand Rounds")])
    assert "13:00" in notices[0]["message"] and "12:00" in notices[0]["message"]


def test_all_day_event_takes_known_time_without_a_conflict():
    [e], notices = merge([ev("google", "Spring Symposium"),
                          ev("alphonsus", "Spring Symposium", start="2027-02-02", end="2027-02-02")])
    assert (e["start"], e["allDay"], notices) == ("2027-02-02T12:00:00-07:00", False, [])


def test_problems():
    assert problems(ev("x", "Fine")) == []
    assert problems(ev("x", "Night", start="2027-02-02T01:00:00-07:00"))
    assert problems(ev("x", "Hindson", start="2027-01-14T04:00:00-07:00", end="2027-01-17T11:00:00-07:00"))
    assert problems(ev("x", "Early rounds", start="2027-02-02T06:30:00-07:00")) == []
    assert problems(ev("x", "Backwards", end="2027-02-02T11:00:00-07:00"))
    assert problems(ev("x", ""))
    assert problems(ev("x", "Endless", start="2027-02-02", end="2027-05-02"))


def test_window_keeps_recent_past_and_next_year_only():
    assert in_window(ev("x", "a", start="2026-11-15", end="2026-11-15"), NOW)
    assert not in_window(ev("x", "a", start="2026-08-01", end="2026-08-01"), NOW)
    assert not in_window(ev("x", "a", start="2028-03-01", end="2028-03-01"), NOW)


def test_idaho_cme_calendar_beats_google_but_not_acms():
    hindson = ev("google", "50th Annual Hindson Winter Conference", start="2027-01-14T04:00:00-07:00", end="2027-01-17T11:00:00-07:00")
    host = ev("uidaho", "2027 50th Annual Hindson Winter Conference", start="2027-01-14T16:00:00-07:00", end="2027-01-17T11:00:00-07:00")
    [e], _ = merge([hindson, host])
    assert e["start"][11:16] == "16:00" and problems(e) == []
    [e], _ = merge([ev("uidaho", "2027 ACMS Winter Clinics"), ev("imis", "2027 ACMS Winter Clinics")])
    assert e["source"] == "imis"


def test_ahec_prefix_does_not_prevent_a_match():
    assert same_event(ev("google", "SW ID AHEC: PCOS and the use of GLP-1s"), ev("uidaho", "PCOS and the use of GLP-1s"))
