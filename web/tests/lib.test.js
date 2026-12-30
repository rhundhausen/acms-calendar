const test = require("node:test");
const assert = require("node:assert/strict");
const L = require("../assets/js/lib.js");

const ev = (title, start, end, extra = {}) =>
  ({ id: title, source: "google", title, start, end, allDay: start.length === 10, location: null, descriptionHtml: "", ...extra });
const at = (day, from, to) => [`2027-01-${day}T${from}:00-07:00`, `2027-01-${day}T${to}:00-07:00`];

test("day arithmetic crosses months, years and daylight saving changes", () => {
  assert.equal(L.addDays("2026-12-31", 1), "2027-01-01");
  assert.equal(L.addDays("2027-03-14", 1), "2027-03-15");
  assert.equal(L.addDays("2027-03-01", -1), "2027-02-28");
});

test("adding months stays inside the shorter month", () => {
  assert.equal(L.addMonths("2027-01-31", 1), "2027-02-28");
  assert.equal(L.addMonths("2027-01-15", -1), "2026-12-15");
});

test("month grid has whole Sunday-to-Saturday weeks and no spare ones", () => {
  const weeks = L.monthWeeks("2027-01-15");
  assert.equal(weeks[0][0], "2026-12-27");
  assert.equal(weeks.at(-1)[6], "2027-02-06");
  assert.equal(L.monthWeeks("2026-02-10").length, 4);
});

test("times read like Google Calendar", () => {
  assert.equal(L.clock("2027-01-11T07:30:00-07:00"), "7:30am");
  assert.equal(L.clock("2027-01-11T12:00:00-07:00"), "12pm");
  assert.equal(L.clock("2027-01-11T00:00:00-07:00"), "12am");
});

test("when text covers timed, all-day and multi-day events", () => {
  assert.equal(L.whenText(ev("a", ...at("11", "07:30", "09:00"))), "Monday, January 11, 2027, 7:30am to 9am");
  assert.equal(L.whenText(ev("a", "2027-04-16", "2027-04-16")), "Friday, April 16, 2027");
  assert.equal(L.whenText(ev("a", "2027-01-28", "2027-01-30")), "January 28 to January 30, 2027");
  assert.equal(L.whenText(ev("a", "2027-02-25T17:00:00-07:00", "2027-02-28T10:30:00-07:00")),
    "February 25, 5pm to February 28, 2027, 10:30am");
});

test("events are grouped by host, whatever source they came from", () => {
  const group = (title, source) => L.groupOf({ title, source });
  assert.equal(group("The Breakfast Club", "imis"), "acms");
  assert.equal(group("ACMS M&M Group", "google"), "acms");
  assert.equal(group("Saint Alphonsus Grand Rounds", "google"), "alphonsus");
  assert.equal(group("St. Luke's Children's Lecture Series", "google"), "stlukes");
  assert.equal(group("BOISE VAMC Grand Rounds", "google"), "va");
  assert.equal(group("ECHO UT - Sleep", "google"), "cme");
  assert.equal(group("PCOS and the use of GLP-1s", "uidaho"), "cme");
  assert.equal(group("Vino For Honduras", "google"), "community");
});

const week = ["10", "11", "12", "13", "14", "15", "16"].map((d) => `2027-01-${d}`);

test("week layout stacks overlapping bars and clips them to the week", () => {
  const segs = L.layoutWeek([ev("long", "2027-01-08", "2027-01-12"), ev("short", "2027-01-11", "2027-01-13"),
    ev("timed", ...at("14", "09:00", "10:00"))], week);
  const by = Object.fromEntries(segs.map((s) => [s.event.id, s]));
  assert.deepEqual([by.long.col, by.long.span, by.long.lane, by.long.before], [0, 3, 0, true]);
  assert.deepEqual([by.short.col, by.short.span, by.short.lane], [1, 3, 1]);
  assert.deepEqual([by.timed.col, by.timed.lane, by.timed.bar], [4, 0, false]);
});

test("a full day shows one fewer event and counts the rest", () => {
  const five = [1, 2, 3, 4, 5].map((n) => ev(`e${n}`, ...at("13", `0${n + 3}:00`, `0${n + 4}:00`)));
  const { visible, more } = L.fitLanes(L.layoutWeek(five, week), 3);
  assert.equal(visible.length, 2);
  assert.equal(more[3], 3);
  assert.equal(L.fitLanes(L.layoutWeek(five.slice(0, 3), week), 3).visible.length, 3);
});

test("a bar hidden on a crowded day is counted on every day it covers", () => {
  const segs = [
    { event: 1, col: 0, span: 1, lane: 0 }, { event: 2, col: 0, span: 2, lane: 1 }, { event: 3, col: 0, span: 1, lane: 2 }];
  assert.deepEqual(L.fitLanes(segs, 2).more.slice(0, 2), [2, 1]);
});

test("overlapping timed events sit side by side, separate ones use the full width", () => {
  const boxes = L.layoutDay([ev("a", ...at("13", "09:00", "10:00")), ev("b", ...at("13", "09:30", "11:00")),
    ev("c", ...at("13", "13:00", "14:00"))], "2027-01-13");
  const by = Object.fromEntries(boxes.map((b) => [b.event.id, b]));
  assert.deepEqual([by.a.col, by.a.cols, by.b.col, by.b.cols], [0, 2, 1, 2]);
  assert.deepEqual([by.c.col, by.c.cols, by.c.from, by.c.to], [0, 1, 780, 840]);
});

test("multi-day and all-day events stay out of the hourly grid", () => {
  assert.deepEqual(L.layoutDay([ev("a", "2027-01-13", "2027-01-13"),
    ev("b", "2027-01-13T17:00:00-07:00", "2027-01-15T10:00:00-07:00")], "2027-01-13"), []);
});

test("search needs every word, in title, place or description", () => {
  const e = ev("Winter Clinics", "2027-02-25", "2027-02-28", { location: "Shore Lodge, McCall", descriptionHtml: "<p>Family <strong>retreat</strong></p>" });
  assert.ok(L.matches(e, "clinics mccall"));
  assert.ok(L.matches(e, "RETREAT"));
  assert.ok(!L.matches(e, "clinics boise"));
  assert.ok(!L.matches(e, "strong"));
});

test("Google Calendar link uses Boise time and an exclusive all-day end", () => {
  const timed = new URL(L.googleLink(ev("A & B", ...at("11", "07:30", "09:00"))));
  assert.equal(timed.searchParams.get("dates"), "20270111T073000/20270111T090000");
  assert.equal(timed.searchParams.get("ctz"), "America/Boise");
  assert.equal(timed.searchParams.get("text"), "A & B");
  const day = new URL(L.googleLink(ev("a", "2027-02-28", "2027-02-28")));
  assert.equal(day.searchParams.get("dates"), "20270228/20270301");
});

test("ics file escapes text, uses UTC and folds long lines", () => {
  const ics = L.icsFile(ev("Rounds, part 1; intro", ...at("11", "07:30", "09:00"), { descriptionHtml: `<p>${"long text ".repeat(20)}</p>` }));
  assert.match(ics, /DTSTART:20270111T143000Z\r\n/);
  assert.match(ics, /SUMMARY:Rounds\\, part 1\\; intro\r\n/);
  assert.ok(ics.split("\r\n").every((line) => Buffer.byteLength(line) <= 75));
});

test("only web links are allowed through", () => {
  assert.equal(L.webLink("https://a.org/x"), "https://a.org/x");
  assert.equal(L.webLink("javascript:alert(1)"), null);
  assert.equal(L.webLink(null), null);
});
