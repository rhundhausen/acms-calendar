/* Draws the calendar from data/events.json. */
"use strict";

(() => {
  const BOISE = "America/Boise";
  const PAGE_SIZE = 60;
  const $ = (id) => document.getElementById(id);
  const main = $("calendar");
  const small = matchMedia("(max-width: 760px)");

  const state = { view: small.matches ? "schedule" : "month", date: today(), query: "", off: new Set(), shown: PAGE_SIZE, earlier: false };
  let events = [];
  let miniMonth = state.date;
  let scrolledTo = "";

  // --- Helpers ---
  function boiseNow() {
    return new Date().toLocaleString("sv-SE", { timeZone: BOISE }).replace(" ", "T"); // "YYYY-MM-DDTHH:MM:SS"
  }
  function today() {
    return new Date().toLocaleDateString("sv-SE", { timeZone: BOISE });
  }
  function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
      if (value == null || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "style") for (const [k, v] of Object.entries(value)) node.style.setProperty(k, v);
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : value);
    }
    node.append(...children.filter((c) => c != null && c !== false));
    return node;
  }
  const names = (...list) => list.filter(Boolean).join(" ");
  const on = () => events.filter((e) => !state.off.has(e.group));
  const isPast = (e) => (e.allDay ? Lib.lastDay(e) < today() : e.end.slice(0, 19) < boiseNow());
  const label = (e) => `${e.title}, ${Lib.whenText(e)}`;
  const arrow = (path) => {
    const box = el("span", { "aria-hidden": "true" });
    box.innerHTML = `<svg viewBox="0 0 24 24"><path d="${path}"/></svg>`;
    return box;
  };

  // --- Address bar: keeps the view shareable ---
  function readHash() {
    const params = new URLSearchParams(location.hash.slice(1));
    if (["day", "week", "month", "schedule"].includes(params.get("view"))) state.view = params.get("view");
    const date = params.get("date");
    if (/^\d{4}-\d{2}-\d{2}$/.test(date || "") && !isNaN(Date.parse(date))) state.date = date;
    return params.get("event");
  }
  function writeHash(eventId) {
    const params = new URLSearchParams({ view: state.view, date: state.date });
    if (eventId) params.set("event", eventId);
    history.replaceState(null, "", `#${params}`);
  }

  // --- Moving around ---
  function go(changes) {
    Object.assign(state, { shown: PAGE_SIZE, earlier: false }, changes);
    miniMonth = state.date;
    if (!("query" in changes)) {
      state.query = "";
      $("search").value = "";
    }
    writeHash();
    draw();
  }
  function step(direction) {
    const { view, date } = state;
    go({ date: view === "day" ? Lib.addDays(date, direction) : view === "week" ? Lib.addDays(date, 7 * direction)
      : Lib.addMonths(`${date.slice(0, 7)}-01`, direction) });
  }

  // --- Drawing ---
  function draw() {
    $("title").textContent = titleText();
    for (const button of $("views").children) button.setAttribute("aria-pressed", String(!state.query && button.dataset.view === state.view));
    drawMini();
    if (state.query) drawResults();
    else ({ month: drawMonth, week: drawTimes, day: drawTimes, schedule: drawSchedule })[state.view]();
  }

  function titleText() {
    if (state.query) return "Search results";
    const { year, month } = Lib.parts(state.date);
    if (state.view === "day") return Lib.dayText(state.date);
    if (state.view === "week") {
      const days = Lib.week(state.date), a = Lib.parts(days[0]), b = Lib.parts(days[6]);
      const name = (p) => Lib.MONTHS[p.month].slice(0, 3);
      if (a.month !== b.month) return a.year === b.year ? `${name(a)} - ${name(b)} ${b.year}` : `${name(a)} ${a.year} - ${name(b)} ${b.year}`;
    }
    return `${Lib.MONTHS[month]} ${year}`;
  }

  function drawMini() {
    const { year, month } = Lib.parts(miniMonth);
    const busy = new Set(on().filter((e) => !Lib.isBar(e)).map(Lib.firstDay));
    on().filter(Lib.isBar).forEach((e) => {
      for (let d = Lib.firstDay(e); d <= Lib.lastDay(e); d = Lib.addDays(d, 1)) busy.add(d);
    });
    const turn = (n) => () => {
      miniMonth = Lib.addMonths(miniMonth, n);
      drawMini();
      $("mini").querySelectorAll(".mini-head button")[n < 0 ? 0 : 1].focus();
    };
    $("mini").replaceChildren(
      el("div", { class: "mini-head" }, el("h3", {}, `${Lib.MONTHS[month]} ${year}`), el("div", { class: "arrows" },
        el("button", { class: "icon", "aria-label": "Previous month", onclick: turn(-1) }, arrow("M15 5l-7 7 7 7")),
        el("button", { class: "icon", "aria-label": "Next month", onclick: turn(1) }, arrow("M9 5l7 7-7 7")))),
      el("div", { class: "mini-grid" },
        ...Lib.WEEKDAYS.map((d) => el("span", { "aria-hidden": "true" }, d[0])),
        ...Lib.monthWeeks(miniMonth).flat().map((d) => el("button", {
          class: names(d.slice(0, 7) !== miniMonth.slice(0, 7) && "outside", d === state.date && "selected", d === today() && "today", busy.has(d) && "busy"),
          "aria-label": Lib.dayText(d) + (busy.has(d) ? ", has events" : ""), "aria-current": d === today() && "date",
          onclick: () => go({ date: d }),
        }, String(Lib.parts(d).date)))));
  }

  function chip(seg, props = {}) {
    const e = seg.event;
    return el("button", { class: names("chip", e.group, seg.bar && "bar", seg.before && "before", seg.after && "after", isPast(e) && "past"),
      "aria-label": label(e), title: e.title, onclick: () => showEvent(e), ...props },
      !e.allDay && !seg.before && el("time", {}, Lib.clock(e.start)), el("b", {}, e.title));
  }

  function drawMonth() {
    const weeks = Lib.monthWeeks(state.date), month = state.date.slice(0, 7);
    const grid = el("div", { class: "weeks" });
    main.replaceChildren(el("div", { class: "month" },
      el("div", { class: "weekdays" }, ...Lib.WEEKDAYS.map((d) => el("span", { "aria-label": d }, d.slice(0, 3)))), grid));
    const lanes = Math.max(1, Math.floor((grid.clientHeight / weeks.length - 30) / 22));
    for (const days of weeks) {
      const { visible, more } = Lib.fitLanes(Lib.layoutWeek(on(), days), lanes);
      const outside = (d) => d.slice(0, 7) !== month && "outside";
      grid.append(el("div", { class: "week" },
        ...days.map((d, i) => el("div", { class: names("cell", outside(d)), style: { "grid-column": i + 1 } })),
        ...days.map((d, i) => el("button", { class: names("date", outside(d), d === today() && "today"), style: { "grid-column": i + 1 },
          "aria-label": `${Lib.dayText(d, { weekday: true })}, open day`, onclick: () => go({ view: "day", date: d }) },
          Lib.parts(d).date === 1 ? `${Lib.MONTHS[Lib.parts(d).month].slice(0, 3)} 1` : String(Lib.parts(d).date))),
        ...[...visible].sort((a, b) => a.col - b.col || a.lane - b.lane)
          .map((s) => chip(s, { style: { "grid-column": `${s.col + 1} / span ${s.span}`, "grid-row": s.lane + 2 } })),
        ...more.map((n, i) => n > 0 && el("button", { class: "more-link", style: { "grid-column": i + 1, "grid-row": lanes + 1 },
          "aria-label": `${n} more on ${Lib.dayText(days[i])}`, onclick: () => showDay(days[i]) }, small.matches ? `+${n}` : `+${n} more`))));
    }
  }

  function drawTimes() {
    const days = state.view === "day" ? [state.date] : Lib.week(state.date);
    const bars = Lib.layoutWeek(on().filter(Lib.isBar), Lib.week(state.date)).filter((s) => days.length === 7 || Lib.onDay(s.event, days[0]));
    const rows = [...new Set(bars.map((b) => b.lane))].sort((a, b) => a - b);
    const now = boiseNow();
    const pct = (n) => `${n}%`;

    const column = (day) => el("div", { class: "column" },
      ...Lib.layoutDay(on(), day).map(({ event: e, from, to, col, cols }) => el("button", {
        class: names("block", e.group, to - from < 45 && "short", isPast(e) && "past"), "aria-label": label(e), title: e.title, onclick: () => showEvent(e),
        style: { top: `calc(${from / 60} * var(--hour))`, height: `calc(${(to - from) / 60} * var(--hour))`, left: pct((col / cols) * 100), width: pct(100 / cols) },
      }, el("b", {}, e.title), to - from >= 45 && el("span", {}, `${Lib.clock(e.start)} - ${Lib.clock(e.end)}`))),
      day === now.slice(0, 10) && el("div", { class: "now", style: { top: `calc(${Lib.minutes(now) / 60} * var(--hour))` } }));

    const view = el("div", { class: "time-view", tabindex: "0", role: "region", "aria-label": "Hours" },
      el("div", { class: "time-inner", style: { "--n": days.length, "--min": days.length === 7 ? "620px" : "0" } },
        el("div", { class: "time-head" },
          el("div", { class: "days" }, el("span"), ...days.map((d) => el("div", { class: "day-name" }, Lib.WEEKDAYS[Lib.weekday(d)].slice(0, 3),
            el("button", { class: d === today() && "today", "aria-label": `${Lib.dayText(d, { weekday: true })}, open day`,
              onclick: () => go({ view: "day", date: d }) }, String(Lib.parts(d).date))))),
          bars.length > 0 && el("div", { class: "days all-day" }, el("small", {}, "all day"),
            ...bars.map((s) => chip(s, { style: { "grid-row": rows.indexOf(s.lane) + 1,
              "grid-column": days.length === 1 ? "2" : `${s.col + 2} / span ${s.span}` } })))),
        el("div", { class: "days hours" },
          el("div", { class: "hour-labels" }, ...Array.from({ length: 23 }, (_, i) =>
            el("span", { style: { top: `calc(${i + 1} * var(--hour))` } }, Lib.clock(`2000-01-01T${String(i + 1).padStart(2, "0")}:00`)))),
          ...days.map(column))));
    const old = main.querySelector(".time-view"), key = state.view + days[0];
    const top = old && scrolledTo === key ? old.scrollTop : null;
    main.replaceChildren(view);
    const first = Math.min(8, ...days.flatMap((d) => Lib.layoutDay(on(), d).map((b) => Math.floor(b.from / 60))));
    view.scrollTop = top ?? Math.max(0, first - 0.5) * (view.querySelector(".hours").clientHeight / 24);
    scrolledTo = key;
  }

  function list(items, fromDay) {
    const box = el("div", { class: "schedule" });
    let month = "", day = "", rows;
    for (const e of items.slice(0, state.shown)) {
      const d = fromDay && Lib.firstDay(e) < fromDay ? fromDay : Lib.firstDay(e);
      if (d.slice(0, 7) !== month) {
        month = d.slice(0, 7);
        box.append(el("h3", { class: "sched-month" }, `${Lib.MONTHS[Lib.parts(d).month]} ${Lib.parts(d).year}`));
      }
      if (d !== day) {
        day = d;
        rows = el("div");
        box.append(el("section", { class: "sched-day", "aria-label": Lib.dayText(d, { weekday: true }) },
          el("div", { class: "sched-date" }, el("strong", { class: d === today() && "today" }, String(Lib.parts(d).date)), Lib.WEEKDAYS[Lib.weekday(d)].slice(0, 3)), rows));
      }
      const oneDay = Lib.firstDay(e) === Lib.lastDay(e);
      const short = (x) => `${Lib.MONTHS[Lib.parts(x).month].slice(0, 3)} ${Lib.parts(x).date}`;
      rows.append(el("button", { class: names("row", e.group, isPast(e) && "past"), onclick: () => showEvent(e) },
        el("time", {}, oneDay ? (e.allDay ? "All day" : `${Lib.clock(e.start)} - ${Lib.clock(e.end)}`) : `${short(Lib.firstDay(e))} - ${short(Lib.lastDay(e))}`),
        el("b", {}, e.title, e.location && el("small", {}, e.location))));
    }
    if (items.length > state.shown) box.append(el("button", { class: "outline", onclick: () => {
      const { scrollTop } = main.querySelector(".schedule");
      state.shown += PAGE_SIZE;
      draw();
      main.querySelector(".schedule").scrollTop = scrollTop;
    } }, `Show more (${items.length - state.shown} left)`));
    return box;
  }

  const message = (text, action, onclick) => el("div", { class: "message" }, text, action && el("button", { class: "outline", onclick }, action));

  function drawSchedule() {
    const items = on().filter((e) => Lib.lastDay(e) >= state.date)
      .sort((a, b) => Math.sign((Lib.firstDay(a) >= state.date) - (Lib.firstDay(b) >= state.date)) || Lib.byStart(a, b));
    main.replaceChildren(items.length ? list(items, state.date) : message("No events from this date on.", "Go to today", () => go({ date: today() })));
  }

  function drawResults() {
    const found = on().filter((e) => Lib.matches(e, state.query)).sort(Lib.byStart);
    const items = state.earlier ? found : found.filter((e) => Lib.lastDay(e) >= today());
    const past = found.length - items.length;
    const showEarlier = () => {
      state.earlier = true;
      draw();
    };
    const text = `Show ${past} earlier`;
    if (!items.length) {
      const hint = state.off.size ? " Some calendars are turned off." : "";
      main.replaceChildren(message(`No upcoming events match "${state.query}".${hint}`, past > 0 && text, showEarlier));
      return;
    }
    const box = list(items);
    if (past) box.prepend(el("button", { class: "outline", onclick: showEarlier }, text));
    main.replaceChildren(box);
  }

  // --- Pop-ups ---
  function open(dialog, title, body, foot) {
    dialog.replaceChildren(
      el("div", { class: "dialog-head" }, el("h2", { id: `${dialog.id}-title` }, title),
        el("button", { class: "icon", "aria-label": "Close", onclick: () => dialog.close() }, arrow("M6 6l12 12M18 6L6 18"))),
      body, foot || "");
    if (!dialog.open) dialog.showModal();
    body.scrollTop = 0;
  }

  function showDay(day) {
    const items = on().filter((e) => Lib.onDay(e, day)).sort((a, b) => Lib.isBar(b) - Lib.isBar(a) || Lib.byStart(a, b));
    open($("more"), Lib.dayText(day, { weekday: true, year: false }), el("div", { class: "dialog-body" }, ...items.map((e) => chip({ event: e, bar: Lib.isBar(e) }))));
  }

  function showEvent(e) {
    const external = (url, text, className) => el("a", { href: url, target: "_blank", rel: "noopener", class: className }, text);
    const registration = Lib.webLink(e.registrationUrl), page = Lib.webLink(e.url);
    const online = /^(virtual|online)\b/i.test(e.location || "");
    const field = (name, ...value) => [el("dt", {}, name), el("dd", {}, ...value)];

    const description = el("div", { class: "description" });
    description.innerHTML = e.descriptionHtml || ""; // cleaned by the ingestion script; the page's security policy also blocks scripts
    description.querySelectorAll("a").forEach((a) => Object.assign(a, { target: "_blank", rel: "noopener" }));

    const copy = el("button", { class: "outline", onclick: async () => {
      try {
        await navigator.clipboard.writeText(location.href);
        copy.textContent = "Link copied";
      } catch {
        copy.textContent = "Copy it from the address bar";
      }
    } }, "Copy link");
    const download = el("button", { class: "outline", onclick: () => {
      const url = URL.createObjectURL(new Blob([Lib.icsFile(e)], { type: "text/calendar" }));
      el("a", { href: url, download: `${e.title.replace(/[^\w ]+/g, "").trim().slice(0, 60) || "event"}.ics` }).click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    } }, "Outlook / Apple (.ics)");

    writeHash(e.id);
    open($("details"), e.title,
      el("div", { class: "dialog-body" },
        el("dl", {},
          ...field("When", Lib.whenText(e), !e.allDay && " (Mountain Time)"),
          ...(e.location ? field("Where", online ? e.location : external(`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(e.location)}`, e.location)) : []),
          ...field("Calendar", el("span", { class: names("dot", e.group) }), Lib.GROUPS.find(([id]) => id === e.group)[1]),
          ...(e.attachments.some((a) => Lib.webLink(a.url)) ? field("Files", ...e.attachments.filter((a) => Lib.webLink(a.url)).map((a) => el("div", {}, external(a.url, a.name)))) : [])),
        e.audienceNote && el("p", { class: "audience" }, e.audienceNote),
        e.descriptionHtml && description),
      el("div", { class: "dialog-foot" },
        registration && external(registration, "Register or learn more", "primary"),
        page && page !== registration && external(page, "Event page", "outline"),
        external(Lib.googleLink(e), "Add to Google Calendar", "outline"), download, copy));
  }

  // --- Setup ---
  function drawGroups() {
    const upcoming = events.filter((e) => !isPast(e));
    $("groups").replaceChildren(...Lib.GROUPS.map(([id, name]) => {
      const box = el("input", { type: "checkbox", onchange: () => {
        state.off[box.checked ? "delete" : "add"](id);
        try { localStorage.setItem("calendars-off", JSON.stringify([...state.off])); } catch { /* private browsing */ }
        draw();
      } });
      box.checked = !state.off.has(id);
      return el("label", { class: id, title: "Number of upcoming events" }, box, el("span", {}, name), el("small", {}, String(upcoming.filter((e) => e.group === id).length)));
    }));
  }

  function listen() {
    $("today").onclick = () => go({ date: today() });
    $("prev").onclick = () => step(-1);
    $("next").onclick = () => step(1);
    $("print").onclick = () => print();
    $("menu").onclick = () => {
      document.body.classList.toggle("no-sidebar");
      $("menu").setAttribute("aria-expanded", String(!document.body.classList.contains("no-sidebar")));
      draw();
    };
    $("views").onclick = (click) => click.target.dataset.view && go({ view: click.target.dataset.view });
    $("search").oninput = () => go({ query: $("search").value.trim() });
    for (const dialog of [$("details"), $("more")]) {
      dialog.addEventListener("click", (click) => click.target === dialog && dialog.close());
    }
    $("details").addEventListener("close", () => $("details").open || writeHash()); // "close" arrives late, maybe after another event opened
    addEventListener("hashchange", () => {
      const event = events.find((e) => e.id === readHash());
      miniMonth = state.date;
      draw();
      if (event) showEvent(event);
    });
    let timer;
    addEventListener("resize", () => {
      clearTimeout(timer);
      timer = setTimeout(() => state.view === "month" && !state.query && drawMonth(), 100);
    });
    setInterval(() => ["day", "week"].includes(state.view) && !state.query && !document.querySelector("dialog[open]") && !main.contains(document.activeElement) && drawTimes(), 60000);
    addEventListener("keydown", (key) => {
      if (key.ctrlKey || key.metaKey || key.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(key.target.tagName) || document.querySelector("dialog[open]")) return;
      const actions = { t: () => go({ date: today() }), d: () => go({ view: "day" }), w: () => go({ view: "week" }), m: () => go({ view: "month" }),
        a: () => go({ view: "schedule" }), j: () => step(1), n: () => step(1), k: () => step(-1), p: () => step(-1), "/": () => $("search").focus() };
      const action = actions[key.key.toLowerCase()];
      if (action) {
        key.preventDefault();
        action();
      }
    });
  }

  async function start() {
    if (small.matches) document.body.classList.add("no-sidebar");
    $("menu").setAttribute("aria-expanded", String(!small.matches));
    try { state.off = new Set(JSON.parse(localStorage.getItem("calendars-off") || "[]")); } catch { /* private browsing */ }
    try {
      const response = await fetch(main.dataset.events, { cache: "no-cache" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      events = data.events.map((e) => ({ ...e, group: Lib.groupOf(e) })).sort(Lib.byStart);
      $("updated").textContent = `Updated ${Lib.dayText(data.generatedAt.slice(0, 10))}, ${Lib.clock(data.generatedAt)}. Times are Mountain Time.`;
    } catch (error) {
      console.error(error);
      main.replaceChildren(message("The events could not be loaded.", "Try again", () => location.reload()));
      return;
    }
    const linked = events.find((e) => e.id === readHash());
    miniMonth = state.date;
    drawGroups();
    listen();
    draw();
    if (linked) showEvent(linked);
  }

  start();
})();
