"""Refreshing the data files.

Each source's last good result is kept in <out>/sources/, so one broken source never
removes its events from the calendar.
"""
import json
from concurrent.futures import ThreadPoolExecutor

from .merge import in_window, merge, problems


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def read_events(path):
    return json.loads(path.read_text(encoding="utf-8"))["events"] if path.exists() else []


def upcoming(events, now):
    return sum(e["end"][:10] >= now.date().isoformat() for e in events)


def dropped_sharply(old, new):
    return (old > 0 and new == 0) or (old >= 4 and new < old / 2)


def run(sources, out, now, accept=()):
    """Read `sources` (name -> function), write the files, return 1 if any source failed."""
    notices, failed = [], False
    with ThreadPoolExecutor() as pool:
        jobs = {name: pool.submit(read) for name, read in sources.items()}
    for name, job in jobs.items():
        path = out / "sources" / f"{name}.json"
        try:
            events, notes = job.result()
            old, new = upcoming(read_events(path), now), upcoming(events, now)
            if name not in accept and dropped_sharply(old, new):
                raise ValueError(f"upcoming events fell from {old} to {new}. If that is right, run again with --accept {name}")
        except Exception as error:  # any failure means: keep the last good result
            failed = True
            notices.append({"source": name, "message": f"FAILED, kept last good events: {error}"})
            continue
        write(path, {"updatedAt": now.isoformat(timespec="seconds"), "events": sorted(events, key=lambda e: (e["start"], e["id"]))})
        notices += notes

    everything = [e for path in sorted((out / "sources").glob("*.json")) for e in read_events(path)]
    merged, conflicts = merge([e for e in everything if in_window(e, now)])
    merged.sort(key=lambda e: (e["start"], e["id"]))
    held = [{"event": e, "reasons": problems(e)} for e in merged if problems(e)]
    stamp = now.isoformat(timespec="seconds")
    write(out / "events.json", {"generatedAt": stamp, "timeZone": "America/Boise",
                                "events": [e for e in merged if not problems(e)]})
    write(out / "review.json", {"generatedAt": stamp, "held": held, "notices": notices + conflicts})
    return int(failed)
