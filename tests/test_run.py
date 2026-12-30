import json
from datetime import datetime
from zoneinfo import ZoneInfo

from ingest.run import run
from tests.test_merge import ev

NOW = datetime(2026, 12, 30, 12, tzinfo=ZoneInfo("America/Boise"))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source(*titles, **extra):
    return lambda: ([ev("a", t, **extra) for t in titles], [])


def broken():
    raise RuntimeError("site down")


def test_writes_sorted_events(tmp_path):
    late = ev("a", "Late", start="2027-03-01", end="2027-03-01")
    assert run({"a": lambda: ([late, ev("a", "Early")], [])}, tmp_path, NOW) == 0
    data = read(tmp_path / "events.json")
    assert [e["title"] for e in data["events"]] == ["Early", "Late"]
    assert data["timeZone"] == "America/Boise"


def test_suspect_events_are_held_out_of_events_json(tmp_path):
    run({"a": source("Night", start="2027-02-02T01:00:00-07:00")}, tmp_path, NOW)
    assert read(tmp_path / "events.json")["events"] == []
    assert read(tmp_path / "review.json")["held"][0]["event"]["title"] == "Night"


def test_failed_source_keeps_last_good_events_and_signals_failure(tmp_path):
    run({"a": source("Talk")}, tmp_path, NOW)
    assert run({"a": broken}, tmp_path, NOW) == 1
    assert [e["title"] for e in read(tmp_path / "events.json")["events"]] == ["Talk"]
    assert "site down" in read(tmp_path / "review.json")["notices"][0]["message"]


def test_sudden_drop_keeps_last_good_events_unless_accepted(tmp_path):
    run({"a": source("One", "Two", "Three", "Four")}, tmp_path, NOW)
    assert run({"a": source("One")}, tmp_path, NOW) == 1
    assert len(read(tmp_path / "events.json")["events"]) == 4
    assert run({"a": source("One")}, tmp_path, NOW, accept=["a"]) == 0
    assert len(read(tmp_path / "events.json")["events"]) == 1


def test_running_one_source_keeps_the_others(tmp_path):
    run({"a": source("Talk"), "b": lambda: ([ev("b", "Other thing")], [])}, tmp_path, NOW)
    run({"b": lambda: ([ev("b", "Other thing")], [])}, tmp_path, NOW)
    assert len(read(tmp_path / "events.json")["events"]) == 2
