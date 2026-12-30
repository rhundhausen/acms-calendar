# ACMS Calendar

A standalone events calendar for the
[Ada County Medical Society](https://adamedicalsociety.org) (ACMS) in Boise, Idaho.

> **Status: early development.** The ingestion script and the website run locally. The
> nightly job and hosting are not set up yet.

## Goal

Give physicians and the local medical community an events calendar that matches the look
and feel of the ACMS website. It will eventually be hosted at
`https://calendar.adamedicalsociety.org`.

## How it will work

```
Event sources --> nightly ingestion script --> events.json --> calendar website
                  (GitHub Actions)
```

1. A scheduled GitHub Actions job collects events from the ACMS sources.
2. The job cleans them up and writes them to a `.json` file.
3. The website reads that file and displays the calendar.

### Event sources

- **Medical Community Calendar:** a public Google Calendar of local medical events.
- **ACMS Events:** events ACMS hosts and takes registrations for in iMIS.
- **Saint Alphonsus:** Grand Rounds and symposiums.
- **St. Luke's:** provider classes and conferences.
- **University of Idaho CME calendar:** ECHO Idaho, SW Idaho AHEC and other CME.

Events emailed to ACMS are planned but not built. See [event sources](docs/sources.md).

## Viewing the website

The site in `web/` is a [Hugo](https://gohugo.io) site (tested with 0.162.1 extended). From
the repo folder, start it and open <http://localhost:1313/>:

```powershell
hugo server --source web
```

- **Settings:** the title, links and menu are in `web/hugo.toml`.
- **Events:** the build copies `data/events.json` into the site. `review.json` and
  `data/sources/` are not published. Run the ingestion script before the first build.
- **To deploy:** run `npx wrangler deploy` in `web/`. It builds the site and publishes it to
  <https://calendar.accentient.com> on Cloudflare (see `web/wrangler.toml`).
- **Search engines:** `noindex = true` in `web/hugo.toml` asks them not to list the site
  while it is under review.
- **To run the site's tests:** `node --test web/tests/*.test.js`

Keyboard shortcuts match Google Calendar: `d`, `w`, `m` and `a` change the view, `t` goes to
today, `j` and `k` move forward and back, and `/` searches.

## Nightly updates

`.github/workflows/update-calendar.yml` collects events, saves `data/` and deploys the site
each night. It needs two repository secrets: `CLOUDFLARE_API_TOKEN` and
`CLOUDFLARE_ACCOUNT_ID`. To run it at any time, use "Run workflow" on the Actions tab.

## Running the ingestion script

Needs Python 3.14 (the version it has been tested on). In PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m ingest      # refresh the data folder
.venv\Scripts\python -m pytest      # run the tests
```

Add `--source stlukes` to read one source, or `--help` for all options.

| File | Contents |
|---|---|
| `data/events.json` | The events the website will show: the past 90 days and the next year |
| `data/review.json` | Events held back because something looks wrong, plus notes such as conflicting times |
| `data/sources/` | The last good result from each source |

- **Duplicates** are combined. The host's own listing wins over the Google calendar, and
  `alsoIn` names the other sources.
- **All-day events** have plain dates, and `end` is the last day of the event.
- **If a source fails** or its upcoming events drop sharply, its last good events are kept and
  the script exits with code 1. If the drop is right, run again with `--accept <source>`.
- **Held events** are fixed at the source. For example, correct the time in the Google
  calendar and run the script again.

## Documentation

- [Event sources](docs/sources.md): what each hospital and ACMS source offers
- [Ideas and findings](docs/ideas.md): research on the current calendars, proposals and
  open questions

## Submitting an event

To have an event listed, use the
[ACMS event submission form](https://form.jotform.com/91744926263161). Listings are
subject to ACMS review and approval.

## License

The code in this repository is released into the public domain under the
[Unlicense](LICENSE). This does not cover the ACMS name, logo and branding, or event
content, which belong to their respective owners.
