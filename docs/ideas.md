# ACMS Calendar: ideas and findings

Status: early ideas, 2026-12-30. Nothing here is an approved design. Items marked
"Proposal" are suggestions to react to.

## What we want

A standalone public calendar for the Ada County Medical Society (ACMS), eventually at
https://calendar.adamedicalsociety.org, that:

- looks and feels like the current ACMS events page
- reads its events from a `.json` file
- has that file refreshed nightly by an ingestion script running from GitHub

The repo will live in GitHub, not Azure DevOps.

## What exists today

| Source | What it holds | How we could read it |
|---|---|---|
| [Medical Community Calendar](https://adamedicalsociety.org/ACMS/Contents/Events/Events.aspx?WebsiteKey=2e3ca4f8-e3b2-426a-9554-c899cfa6a560&hkey=21a977bf-b0ff-4c99-9907-21462f009e60&569efb1cb678=2#569efb1cb678) (embedded Google Calendar) | Local medical events, many submitted through Jotform | [Public iCal feed](https://calendar.google.com/calendar/ical/adacountymedicalsociety%40gmail.com/public/basic.ics), no credentials needed |
| [ACMS Events](https://adamedicalsociety.org/ACMS/ACMS/Contents/Events/Events.aspx?hkey=21a977bf-b0ff-4c99-9907-21462f009e60) (iMIS) | Events ACMS takes registrations for | Public list and detail pages; scraping is more fragile than the feed |

### Google feed, as of 2026-12-30

- About 1,840 entries going back to 2013, in a file of about 1.9 MB.
- 29 entries are dated from today on. That excludes repeats of older recurring events.
- At least one recurring series is open-ended: the M&M Group (Mindfulness & Meditation),
  third Tuesday of each month. The script must expand recurring events.
- 68 entries are all-day events. In iCal their end date is exclusive, so Winter Clinics
  ends "March 1" in the feed but really runs through February 28.
- 199 entries have attachments, given as Google Drive links. **Not yet checked:** whether
  those links open for the public.
- Descriptions are inconsistent HTML: nested bold tags, different wording for
  registration links, and Google Meet boilerplate.

### iMIS, as of 2026-12-30

- Two events listed: the January Breakfast Club (`ACMS2701BC`) and Winter Clinics
  (`ACMS27WC`).
- Detail pages give start and end times, location, description and registration.

### Known pain points

- Jotform submissions need manual cleanup, particularly attachments.
- Jotform's Google Calendar integration does not write the text in the preferred order.
- The iMIS event list has limited presentation options, and setting up events there takes
  a lot of manual work. iMIS events could be created by import instead.

## Issues to handle

**The two sources overlap and can disagree.** Both current iMIS events are also in the
Google calendar, and details such as start times do not always match.

**Nightly means up to a day's delay** for corrections and cancellations.

## Proposals

### Overall shape

```
Google iCal feed ---+
                    +--> ingestion script --> events.json --> static site
iMIS event pages ---+    (GitHub Actions)
```

- **Static site, no server or database.** The page loads `events.json` and draws the
  calendar in the browser.
- **GitHub Pages for hosting.** It supports a custom domain. ACMS would need to add a DNS
  record for `calendar`. Cloudflare Pages is a good alternative.
- **GitHub Actions for the schedule,** plus a manual "run now" option for urgent fixes.
  Running every few hours is an easy change if nightly proves too slow. GitHub disables
  scheduled jobs in public repos after 60 days without repo activity, so watch for that.

### Ingestion

- Start with Google, then add iMIS as a second source.
- Match duplicates by date and similar title, with a small override file for misses.
- When sources disagree, prefer iMIS, since that is where people register.
- Break events into consistent fields so the site controls the order they appear in,
  whatever order Jotform used.
- Sanitize description HTML, because it includes text submitted by the public.
- Publish only a useful window, such as the past few months and the next year.
- If a source fails or returns suspiciously few events, keep the last good
  `events.json` and flag the failure.

### Possible event format

Values below are illustrative.

```json
{
  "id": "imis-ACMS2701BC",
  "source": "imis",
  "title": "The Breakfast Club",
  "start": "2027-01-11T07:30:00-07:00",
  "end": "2027-01-11T09:00:00-07:00",
  "allDay": false,
  "location": "Idaho Medical Association, 305 W Jefferson Street, Boise",
  "descriptionHtml": "<p>...</p>",
  "registrationUrl": "https://adamedicalsociety.org/ACMS/Contents/Events/Event-Display.aspx?EventKey=ACMS2701BC",
  "attachments": []
}
```

### Site

- Month grid like the current calendar, plus a list view that suits phones better.
- ACMS colors, fonts, header and footer, matched to the current site.
- Event details showing when, where, description, registration and attachments.
- A visual distinction between ACMS events and community events, with a filter.
- Keep the "Submit a Medical Community Event" link and the option to subscribe.
- Times shown in Mountain Time.

### Later, if wanted

- Improve the Jotform intake, including attachments.
- Create iMIS events by import.

## Open questions

1. What is prompting the move, and what should the new calendar do that the current page
   doesn't? This decides whether it is a nicer view of the Google calendar or the one
   place for all events.
2. Should iMIS events be included from the start?
3. Is a nightly refresh often enough?
4. Will it replace the current events page, be linked from it, or be embedded in it?
5. Do the attachment links open for the public?
6. Who at ACMS can add the DNS record?
