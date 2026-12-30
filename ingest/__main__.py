"""Command line: python -m ingest"""
import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from functools import lru_cache, partial
from pathlib import Path

import requests

from . import sources
from .dates import TZ
from .run import run

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; event-calendar-reader/1.0)"}


def get(url):
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    if "charset" not in response.headers.get("Content-Type", ""):
        response.encoding = "utf-8"
    return response.text


@lru_cache(maxsize=None)
def is_public(url):
    """False when an attachment sends the visitor to a sign-in page or an error."""
    with requests.get(url, headers=HEADERS, timeout=30, stream=True) as response:
        return response.ok and "accounts.google.com" not in response.url


def main():
    now = datetime.now(TZ)
    readers = {"google": partial(sources.google, get, now, is_public), "imis": partial(sources.imis, get, now),
               "alphonsus": partial(sources.alphonsus, get, now), "stlukes": partial(sources.stlukes, get, now),
               "uidaho": partial(sources.uidaho, get, now)}
    parser = argparse.ArgumentParser(prog="python -m ingest", description="Refresh data/events.json from the event sources.")
    parser.add_argument("--source", action="append", choices=readers, help="read only this source (repeatable)")
    parser.add_argument("--accept", action="append", default=[], choices=readers,
                        help="accept a sharp drop in this source's events (repeatable)")
    parser.add_argument("--out", type=Path, default=Path("data"), help="output folder (default: data)")
    args = parser.parse_args()

    code = run({n: r for n, r in readers.items() if not args.source or n in args.source}, args.out, now, args.accept)
    events = json.loads((args.out / "events.json").read_text(encoding="utf-8"))["events"]
    review = json.loads((args.out / "review.json").read_text(encoding="utf-8"))
    by_source = ", ".join(f"{n} {c}" for n, c in Counter(e["source"] for e in events).most_common())
    print(f"{len(events)} events ({by_source}), {len(review['held'])} held for review")
    for item in review["held"]:
        print(f"  HELD {item['event']['start'][:10]} {item['event']['title']}: {', '.join(item['reasons'])}")
    for note in review["notices"]:
        print(f"  [{note['source']}] {note['message']}")
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
