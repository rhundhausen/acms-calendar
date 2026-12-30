# ACMS Calendar: event sources

Status: checked 2026-12-30. The ingestion script reads the Google feed, iMIS, Saint Alphonsus,
St. Luke's and the University of Idaho CME calendar. Nobody at these hospitals has been contacted.

The calendar is for medical professionals, so this list looks for provider education such as
grand rounds, CME and conferences. Patient classes (childbirth, CPR and so on) are noted
only where they could get mixed in.

"Google feed" means the existing Medical Community Calendar.

## Summary

| Source | Provider events found? | How we could read it | Suggested priority |
|---|---|---|---|
| Google feed | Yes | iCal feed | 1 |
| ACMS Events (iMIS) | Yes | Web pages | 1 |
| Saint Alphonsus | Yes | Table on a web page | 1 |
| St. Luke's | Yes | Web pages, some with structured data | 1 |
| University of Idaho CME | Yes | iCal feed | 1 |
| Emails to ACMS | Yes, per ACMS | AI extraction, then human review | 2 |
| Boise VA | Yes, but not on its website | Already in the Google feed | Covered by Google |
| West Valley (HCA) | In the past; none listed for 2027 | iCal feed for the wider HCA division | 3, recheck |
| Other hospitals | None found | Nothing to read | Email or submission form |

## ACMS sources

### Medical Community Calendar (Google)

- Feed: <https://calendar.google.com/calendar/ical/adacountymedicalsociety%40gmail.com/public/basic.ics>
- Already carries many hospital events, so every hospital source below will create
  duplicates to match.
- See [ideas.md](ideas.md) for details of the feed.

### ACMS Events (iMIS)

- See [ideas.md](ideas.md).

### Emails to ACMS

- No samples reviewed yet, so format, volume and senders are unknown.
- Probably needs AI to extract the details, with a person approving each event.

## Other CME providers

### University of Idaho CME calendar

- Feed: <https://cme.shamp.uidaho.edu/calendar.ics>, with 93 upcoming events when checked.
- Covers ECHO Idaho, SW Idaho AHEC, and some conferences run by others, such as the Hindson
  Winter Conference. Only some of these are in the Google feed.
- The feed gives a title, times and a link to the event page, but no description or location.
- The site asks automated readers to wait 10 seconds between requests. The script makes one.

## Hospitals with provider events

### Saint Alphonsus Health System (Boise, Nampa)

- [Grand Rounds CME](https://www.saintalphonsus.org/grand-rounds-cme): a plain table with
  2027 dates from February to November. It also lists the Spring Education Symposium
  (April 16) and the Climate and Health Symposium (September 24). This is the main page to read.
- [Primary Care CME](https://www.saintalphonsus.org/primary-care-cme): 2027 dates are
  "coming soon".
- [Events search](https://www.saintalphonsus.org/events-search): no events in the page as
  downloaded. They may load separately in the browser; not investigated.
- No feed found. A page redesign would break the script.
- **Restricted:** the page says Grand Rounds CME is available only to Trinity Health
  colleagues and affiliates.
- **Conflict:** the page gives Grand Rounds as live at 12:00 p.m. with a recorded viewing at
  1:00 p.m. The Google feed lists them at 1:00 p.m.

### St. Luke's Health System (Boise, Meridian, Nampa)

- [Provider classes and events](https://stlukesonline.org/en/healthier-communities/classes-and-events/provider-classes-and-events/):
  links to a page for each conference or series. Start here.
- [Continuing education](https://stlukesonline.org/en/for-providers/continuing-education/):
  lists some events the page above does not, such as the climate and health lectures.
- [Children's Lecture Series](https://stlukesonline.org/en/healthier-communities/classes-and-events/childrens-lecture-series/):
  Wednesdays, 12:00 to 1:00 p.m. The page also names the weeks with no lecture, so a simple
  weekly repeat would be wrong.
- No feed found. Some event pages include hidden structured data, but it can be wrong: the
  Concussion Symposium has a 1:00 a.m. start there, while the page itself shows 8:00 a.m. to
  12:30 p.m. The script reads the visible text.
- The "next date" on a series page can be out of date, so the script also looks for dated
  sessions in the description.
- The general classes page mixes in patient classes. Avoid it.

### Boise VA Medical Center

- Its [events page](https://www.va.gov/boise-health-care/events/) showed no upcoming events.
- Its Grand Rounds are already in the Google feed, most recently December 10, 2026. No 2027
  sessions had been added when checked.
- An undated [CME listing](https://acms.memberclicks.net/local-cme-listings), seen only as a
  search summary, says they are open to non-VA physicians. Confirm this with the VA.
- Ask how these reach the Google calendar today, so that route is not lost.

### West Valley Medical Center (Caldwell, HCA)

- Its [public calendar](https://www.westvalleymedctr.com/calendar) had 9 results. The ones
  reviewed were patient classes.
- CME is listed on HCA's [division calendar](https://cme.healthonecares.com/calendar), which
  has an iCal feed. That feed covers HCA hospitals in several states, so it would need
  filtering.
- The feed had no West Valley events for 2027 when checked. A
  [Medicine Grand Rounds series](https://cme.healthonecares.com/node/17015) was listed for 2025.
- Many entries on the division calendar are marked for internal hospital staff only. These
  should be left out.
- The site asks automated readers to wait 10 seconds between requests.

## Hospitals with no provider events found

Only the pages linked here were checked. Listings for these would have to come by email or
through the submission form.

| Hospital | City | Type | What was found |
|---|---|---|---|
| [Treasure Valley Hospital](https://treasurevalleyhospital.com/) | Boise | Surgical | No events link on the home page |
| [Intermountain Hospital](https://intermountainhospital.com/) | Boise | Behavioral health | Referral information only |
| [Cottonwood Creek Behavioral Hospital](https://oceanshealthcare.com/location/cottonwood-creek-behavioral-hospital/) | Meridian | Behavioral health | No events link |
| [Saint Alphonsus Regional Rehabilitation Hospital](https://www.encompasshealth.com/locations/boise-rehab) | Boise | Rehabilitation, with Encompass Health | No events link |
| [Vibra Hospital of Boise](https://vhboise.com/) | Boise | Long-term critical care | No events link on the home page |
| [State Hospital West](https://healthandwelfare.idaho.gov/dhw/state-hospital-west) | Nampa | State adolescent psychiatric | Page not checked for events |
| [Valor Health](https://www.valorhealth.org/news-events) | Emmett | Critical access | Community news and events only |

St. Luke's Rehabilitation Hospital in Boise is part of St. Luke's, above.

## Just outside the Treasure Valley core

ACMS should decide whether these belong.

| Hospital | City | What was found |
|---|---|---|
| [Weiser Memorial Hospital](https://www.weisermemorialhospital.org/community-health-classes) | Weiser | Community classes, no dates; points to Facebook and a phone number |
| [Saint Alphonsus Medical Center - Ontario](https://www.saintalphonsus.org/location/saint-alphonsus-medical-center-ontario) | Ontario, OR | Same website as Saint Alphonsus, above |
| St. Luke's Elmore Medical Center | Mountain Home | Part of St. Luke's, above; not checked separately |

## Left out

- **Southwest Idaho Advanced Care Hospital (Boise):** its owner
  [announced its closure](https://beckershospitalreview.com/finance/idaho-long-term-care-hospital-to-close-lay-off-135-employees.html)
  around 2018. Current status not confirmed.

## Still to confirm

1. Is this hospital list complete? It was built from web searches and a
   [Wikipedia list](https://en.wikipedia.org/wiki/List_of_hospitals_in_Idaho), not from the
   state's licensing list.
2. Are Saint Alphonsus and St. Luke's happy for ACMS to republish their events, and could
   either provide a feed? A feed would be more reliable than reading web pages.
3. Should events restricted to a hospital's own staff or affiliates be listed with a label,
   or left out?
4. Can ACMS share a few sample event emails?
