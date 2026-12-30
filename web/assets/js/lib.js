/* Calendar logic with no page access, so it can be tested in Node.
   Days are "YYYY-MM-DD" strings. Event times already carry Boise's offset, so the clock time
   is read straight from the text and never shifts to the visitor's own time zone. */
"use strict";

const Lib = (() => {
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

  // --- Days ---
  const utc = (day) => new Date(`${day}T00:00:00Z`);
  const iso = (date) => date.toISOString().slice(0, 10);
  const addDays = (day, n) => iso(new Date(utc(day).getTime() + n * 86400000));
  const weekday = (day) => utc(day).getUTCDay();
  const startOfWeek = (day) => addDays(day, -weekday(day));
  const week = (day) => Array.from({ length: 7 }, (_, i) => addDays(startOfWeek(day), i));
  const parts = (day) => ({ year: +day.slice(0, 4), month: +day.slice(5, 7) - 1, date: +day.slice(8, 10) });

  function addMonths(day, n) {
    const { year, month, date } = parts(day);
    const last = new Date(Date.UTC(year, month + n + 1, 0));
    return iso(new Date(Date.UTC(last.getUTCFullYear(), last.getUTCMonth(), Math.min(date, last.getUTCDate()))));
  }

  function monthWeeks(day) {
    const month = day.slice(0, 7);
    const weeks = [];
    for (let d = startOfWeek(`${month}-01`); d.slice(0, 7) <= month; d = addDays(d, 7)) weeks.push(week(d));
    return weeks;
  }

  // --- Events ---
  const firstDay = (e) => e.start.slice(0, 10);
  const lastDay = (e) => e.end.slice(0, 10);
  const isBar = (e) => e.allDay || firstDay(e) !== lastDay(e);
  const minutes = (time) => +time.slice(11, 13) * 60 + +time.slice(14, 16);
  const onDay = (e, day) => firstDay(e) <= day && lastDay(e) >= day;
  const byStart = (a, b) => (a.start < b.start ? -1 : a.start > b.start ? 1 : a.title.localeCompare(b.title));

  const GROUPS = [
    ["acms", "ACMS"],
    ["alphonsus", "Saint Alphonsus"],
    ["stlukes", "St. Luke's"],
    ["va", "Boise VA"],
    ["cme", "ECHO, AHEC and other CME"],
    ["community", "Community"],
  ];

  function groupOf(e) {
    if (e.source === "imis" || /\bACMS\b/.test(e.title)) return "acms";
    if (e.source === "alphonsus" || /alphonsus/i.test(e.title)) return "alphonsus";
    if (e.source === "stlukes" || /st\.? ?luke/i.test(e.title)) return "stlukes";
    if (/VAMC|\bVA\b/i.test(e.title)) return "va";
    if (e.source === "uidaho" || /\b(ECHO|AHEC)\b/.test(e.title)) return "cme";
    return "community";
  }

  const plainText = (html) => (html || "").replace(/<[^>]+>/g, " ").replace(/&nbsp;/g, " ").replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();

  function matches(e, query) {
    const text = `${e.title} ${e.location || ""} ${plainText(e.descriptionHtml)}`.toLowerCase();
    return query.toLowerCase().split(/\s+/).every((word) => text.includes(word));
  }

  function webLink(url) {
    return /^https?:\/\//i.test(url || "") ? url : null;
  }

  // --- Wording ---
  function clock(time) {
    const m = minutes(time), hour = Math.floor(m / 60);
    return `${hour % 12 || 12}${m % 60 ? `:${String(m % 60).padStart(2, "0")}` : ""}${hour < 12 ? "am" : "pm"}`;
  }

  function dayText(day, { weekday: withWeekday = false, year = true } = {}) {
    const p = parts(day);
    return `${withWeekday ? `${WEEKDAYS[weekday(day)]}, ` : ""}${MONTHS[p.month]} ${p.date}${year ? `, ${p.year}` : ""}`;
  }

  function whenText(e) {
    const from = firstDay(e), to = lastDay(e);
    if (from === to) return dayText(from, { weekday: true }) + (e.allDay ? "" : `, ${clock(e.start)} to ${clock(e.end)}`);
    const sameYear = from.slice(0, 4) === to.slice(0, 4);
    return `${dayText(from, { year: !sameYear })}${e.allDay ? "" : `, ${clock(e.start)}`} to ${dayText(to)}${e.allDay ? "" : `, ${clock(e.end)}`}`;
  }

  // --- Layout ---
  /* Places a week's events in rows ("lanes"): bars first, longest first, then timed events in order. */
  function layoutWeek(events, days) {
    const rows = [];
    return events
      .filter((e) => firstDay(e) <= days[6] && lastDay(e) >= days[0])
      .map((e) => {
        const from = firstDay(e) < days[0] ? 0 : days.indexOf(firstDay(e));
        const to = lastDay(e) > days[6] ? 6 : days.indexOf(lastDay(e));
        return { event: e, bar: isBar(e), col: from, span: to - from + 1, before: firstDay(e) < days[0], after: lastDay(e) > days[6] };
      })
      .sort((a, b) => b.bar - a.bar || (a.bar && (a.col - b.col || b.span - a.span)) || byStart(a.event, b.event))
      .map((seg) => {
        const columns = Array.from({ length: seg.span }, (_, i) => seg.col + i);
        let lane = 0;
        while (rows[lane] && columns.some((c) => rows[lane].has(c))) lane++;
        rows[lane] = rows[lane] || new Set();
        columns.forEach((c) => rows[lane].add(c));
        return { ...seg, lane };
      });
  }

  /* Limits a week to `max` lanes. On a day that overflows, the last lane is given to "+N more". */
  function fitLanes(segments, max) {
    const covers = (seg, col) => col >= seg.col && col < seg.col + seg.span;
    const columns = [0, 1, 2, 3, 4, 5, 6];
    const full = columns.filter((c) => segments.some((s) => s.lane >= max && covers(s, c)));
    const hidden = segments.filter((s) => s.lane >= max || (s.lane === max - 1 && full.some((c) => covers(s, c))));
    return {
      visible: segments.filter((s) => !hidden.includes(s)),
      more: columns.map((c) => hidden.filter((s) => covers(s, c)).length),
    };
  }

  /* Places one day's timed events in the hourly grid, sharing the width where they overlap. */
  function layoutDay(events, day) {
    const boxes = events.filter((e) => !isBar(e) && firstDay(e) === day).sort(byStart)
      .map((e) => ({ event: e, from: minutes(e.start), to: Math.max(minutes(e.end), minutes(e.start) + 30) }));
    let cluster = [], clusterEnd = -1;
    const close = () => {
      const cols = Math.max(0, ...cluster.map((b) => b.col)) + 1;
      cluster.forEach((b) => (b.cols = cols));
    };
    for (const box of boxes) {
      if (box.from >= clusterEnd) {
        close();
        cluster = [];
      }
      box.col = 0;
      while (cluster.some((b) => b.col === box.col && b.to > box.from)) box.col++;
      cluster.push(box);
      clusterEnd = Math.max(clusterEnd, box.to);
    }
    close();
    return boxes;
  }

  // --- Adding an event to the visitor's own calendar ---
  const compact = (text) => text.replace(/[-:]/g, "");

  function details(e) {
    const link = webLink(e.registrationUrl) || webLink(e.url);
    return [plainText(e.descriptionHtml), link].filter(Boolean).join("\n\n");
  }

  function googleLink(e) {
    const dates = e.allDay ? [compact(e.start), compact(addDays(e.end, 1))] : [e.start, e.end].map((t) => compact(t.slice(0, 19)));
    const query = new URLSearchParams({ action: "TEMPLATE", text: e.title, dates: dates.join("/"), ctz: "America/Boise",
      details: details(e).slice(0, 1500), location: e.location || "" });
    return `https://calendar.google.com/calendar/render?${query}`;
  }

  function fold(line) {
    const encoder = new TextEncoder();
    let out = "", size = 0;
    for (const char of line) {
      const bytes = encoder.encode(char).length;
      if (size + bytes > 74) {
        out += "\r\n ";
        size = 1;
      }
      out += char;
      size += bytes;
    }
    return out;
  }

  function icsFile(e) {
    const text = (value) => value.replace(/\\/g, "\\\\").replace(/([,;])/g, "\\$1").replace(/\r?\n/g, "\\n");
    const stamp = (time) => `${compact(new Date(time).toISOString().slice(0, 19))}Z`;
    const dates = e.allDay
      ? [`DTSTART;VALUE=DATE:${compact(e.start)}`, `DTEND;VALUE=DATE:${compact(addDays(e.end, 1))}`]
      : [`DTSTART:${stamp(e.start)}`, `DTEND:${stamp(e.end)}`];
    return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//ACMS//Medical Community Calendar//EN", "BEGIN:VEVENT",
      `UID:${e.id}@calendar.adamedicalsociety.org`, `DTSTAMP:${stamp(Date.now())}`, ...dates, `SUMMARY:${text(e.title)}`,
      ...(e.location ? [`LOCATION:${text(e.location)}`] : []), `DESCRIPTION:${text(details(e))}`,
      "END:VEVENT", "END:VCALENDAR", ""].map(fold).join("\r\n");
  }

  return { MONTHS, WEEKDAYS, GROUPS, addDays, addMonths, weekday, startOfWeek, week, parts, monthWeeks, firstDay, lastDay, isBar,
    onDay, byStart, minutes, groupOf, plainText, matches, webLink, clock, dayText, whenText, layoutWeek, fitLanes, layoutDay, googleLink, icsFile };
})();

if (typeof module !== "undefined") module.exports = Lib;
