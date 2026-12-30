from datetime import date, time

import pytest

from ingest.dates import parse_dates, parse_times, span


@pytest.mark.parametrize("text, expected", [
    ("Saturday, Apr 17, 2027", (date(2027, 4, 17), date(2027, 4, 17))),
    ("September 18-19, 2027", (date(2027, 9, 18), date(2027, 9, 19))),
    ("Join us January 28 \u2013 30, 2027!", (date(2027, 1, 28), date(2027, 1, 30))),
    ("January 30 - February 1, 2027", (date(2027, 1, 30), date(2027, 2, 1))),
    ("Every Wednesday, 12-1 p.m.", None),
    ("February 30, 2027", None),
])
def test_parse_dates(text, expected):
    assert parse_dates(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("8 a.m.-12:30 p.m.", (time(8), time(12, 30))),
    ("12-1 p.m.", (time(12), time(13))),
    ("11-1 p.m.", (time(11), time(13))),
    ("12:00 p.m. - 1:00 p.m. MST", (time(12), time(13))),
    ("7:30 AM - 9:00 AM", (time(7, 30), time(9))),
    ("September 18-19, 2027", None),
])
def test_parse_times(text, expected):
    assert parse_times(text) == expected


def test_span_uses_boise_offset_even_when_page_says_mst_in_summer():
    assert span("May 11, 2027 12:00 p.m. - 1:00 p.m. MST") == {
        "start": "2027-05-11T12:00:00-06:00",
        "end": "2027-05-11T13:00:00-06:00",
        "allDay": False,
    }


def test_span_without_time_is_all_day_with_inclusive_end():
    assert span("September 18-19, 2027") == {
        "start": "2027-09-18", "end": "2027-09-19", "allDay": True}
