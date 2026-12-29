"use strict";
const $ = (id) => document.getElementById(id);
const saved = (name) => { try { return localStorage.getItem(`jk-bms-${name}`); } catch { return null; } };
const save = (name, value) => { try { localStorage.setItem(`jk-bms-${name}`, value); } catch { /* private window */ } };
const HIDDEN = "••••••";
const IDLE_AMPS = 0.1;

let language = saved("language") || (navigator.language?.startsWith("en") ? "en" : "fr");
let tab = "overview";
let names = null, state = null, busy = false, message = null, flashShown = null;
let passwords = {}, logs = {}, opened = new Set(), activity = { category: "", before: [], page: null };

/* ---- texts and numbers ---- */
function t(text, values = {}) {
  const french = language === "fr" && (PAGE_FRENCH[text] ?? names?.french[text]);
  return (french || PAGE_ENGLISH[text] || text).replace(/\{(\w+)\}/g, (all, k) => (k in values ? values[k] : all));
}
function number(value, unit = "", decimals = 0, signed = false) {
  if (value === null || value === undefined) return "–";
  const text = new Intl.NumberFormat(language, { minimumFractionDigits: decimals, maximumFractionDigits: decimals,
    signDisplay: signed ? "exceptZero" : "negative" }).format(value).replace("-", "\u2212");
  return unit ? `${text}\u00a0${unit}` : text;
}
function duration(seconds) {
  if (seconds === null || seconds === undefined) return "–";
  const m = Math.floor(seconds / 60);
  return m >= 1440 ? t("{d} d {h} h", { d: Math.floor(m / 1440), h: Math.floor(m % 1440 / 60) })
    : t("{h} h {m} min", { h: Math.floor(m / 60), m: m % 60 });
}
// The clock of a board counts from 2020 in whatever time it was set to: no time zone may be applied.
const moment = (s) => s ? new Intl.DateTimeFormat(language, { dateStyle: "short", timeStyle: "short", timeZone: "UTC" })
  .format(new Date(Date.UTC(2020, 0, 1) + 1000 * s)) : "–";
function day(text) {
  const p = /^(\d\d)(\d\d)(\d\d)$/.exec(text || "");
  return p ? (language === "fr" ? `${p[3]}/${p[2]}/20${p[1]}` : `20${p[1]}-${p[2]}-${p[3]}`) : text || "–";
}
const onOff = (v) => v === null || v === undefined ? "–" : t(v ? "On" : "Off");
function choice(list, value) {
  const known = names.choices[list];
  if (value >= known.length) return String(value);
  return list === "trigger" ? t(known[value]) : `${value} – ${known[value]}`;
}
function ranges(mask, first) {
  const bits = BigInt(mask), runs = [];
  for (let n = 0; bits >> BigInt(n); n++) if (bits >> BigInt(n) & 1n) {
    const last = runs.at(-1);
    if (last && last[1] === n + first - 1) last[1]++; else runs.push([n + first, n + first]);
  }
  return runs.map(([a, b]) => a === b ? a : `${a}–${b}`).join(", ") || t("None");
}
function event(code) {
  if (names.events[code]) return names.events[code][language === "fr" ? 1 : 0];
  for (const [first, text] of [[100, "Cell voltage too high"], [200, "Cell voltage too low"]])
    if (code >= first && code < first + 32) return `${t(text)} (${t("Cell {n}", { n: code - first + 1 })})`;
  return t("Event {n}", { n: code });
}
function valueText(value, unit, decimals) {
  if (value === null || value === undefined) return t("not given by the BMS");
  if (unit === "cell") return number(value + 1);
  if (unit === "clock") return moment(value);
  if (unit === "duration") return duration(value);
  if (unit === "text") return value || "–";
  if (unit === "day") return day(value);
  if (unit === "wires") return ranges(value, 1);
  if (unit === "protocols") return ranges(value, 0);
  if (unit in names.choices) return choice(unit, value);
  if (decimals === null) return onOff(value);
  return number(value, unit, decimals);
}
const rowOf = (key) => [...names.settings, ...names.naming, ...names.offsets].find((r) => r[0] === key);
const settingName = (key) => key.startsWith("wire_offset_")
  ? `${t("Cell connection resistance")} ${key.split("_")[2]}` : rowOf(key) ? t(rowOf(key)[1]) : key;
function settingText(key, value) {
  const limits = names.limits[key];
  if (value === null || value === undefined) return t("not given by the BMS");
  if (names.secret.includes(key)) return value ? HIDDEN : "–";
  if (limits.kind === "switch") return onOff(value);
  if (limits.kind === "choice") return choice(limits.names, value);
  if (limits.kind === "text") return `“${value}”`;
  return number(value, rowOf(key)[2], limits.decimals);
}

/* ---- building the page: only text nodes, never HTML made from data ---- */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "class") node.className = v;
    else if (typeof v === "boolean") node[k] = v;
    else if (v !== null && v !== undefined) node.setAttribute(k, v);
  }
  node.append(...children.flat(9).filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}
function svg(tag, props = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(props)) node.setAttribute(k, v);
  node.append(...children);
  return node;
}
const card = (title, ...body) => el("section", { class: "card" }, title && el("h2", {}, title), ...body);
const alertLine = (level, text) => el("div", { class: `alert ${level}` }, text);
const figure = (name, value, big) => el("div", { class: `figure${big ? " big" : ""}` }, el("span", {}, name), el("b", {}, value));
const pairs = (rows) => el("table", {}, el("tbody", {}, rows.map(([a, b]) =>
  el("tr", {}, el("td", { class: "muted" }, a), el("td", { class: "value" }, b)))));
function folded(id, title, ...body) {
  const node = el("details", { class: "card" }, el("summary", {}, title), ...body);
  node.open = opened.has(id);
  node.addEventListener("toggle", () => node.open ? opened.add(id) : opened.delete(id));
  return node;
}
function meter(soc) {
  return svg("svg", { class: "meter", viewBox: "0 0 100 10", preserveAspectRatio: "none", "aria-hidden": "true" },
    svg("rect", { width: soc || 0, height: 10 }));
}
function table(heads, rows) {
  return el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, heads.map((h) => el("th", {}, t(h))))),
    el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c) => el("td", {}, c)))))));
}

/* ---- pieces ---- */
const direction = (a) => a === null || a === undefined ? t("Current")
  : t(Math.abs(a) < IDLE_AMPS ? "Idle" : a > 0 ? "Charging" : "Discharging");
function headline(o) {
  return [el("div", { class: "figures" }, figure(t("State of charge"), number(o.soc, "%", 1), true),
    figure(t("Remaining"), `${number(o.remaining, "", 1)} / ${number(o.capacity, "Ah")}`),
    figure(t("Left to charge"), number(o.to_charge, "Ah", 2)),
    figure(direction(o.current), number(o.current, "A", 1, true)),
    figure(t("Power"), number(o.power, "W", 0, true)), figure(t("Voltage"), number(o.voltage, "V", 2)), o.more),
  meter(o.soc)];
}
const ofBattery = (b, more) => ({ soc: b.soc, remaining: b.runtime.remaining, capacity: b.runtime.capacity,
  to_charge: b.to_charge, current: b.runtime.current, power: b.power, voltage: b.runtime.voltage, more });
const freshness = (b) => b.age === null ? "" : t(b.fresh ? "Updated {s} s ago" : "Out of date: nothing received for {s} s", { s: b.age });
function alarmLines(b) {
  const known = (list, bit) => list[bit] ? t(list[bit]) : t("Unknown alarm (bit {n})", { n: bit });
  const lines = [...b.alarms.map((n) => alertLine("critical", known(names.alarms, n))),
    ...b.warnings.map((n) => alertLine("warning", known(names.warnings, n)))];
  return lines.length ? lines : [alertLine("good", t(b.fully_charged ? "Fully charged" : "No alarm"))];
}
function cellChart(b) {
  const W = 760, H = 210, L = 52, T = 22, B = 24, mid = T + (H - T - B) / 2, reach = mid - T;
  const gaps = b.cells.map(([n, v]) => [n, 1000 * (v - b.average), v]);
  const worst = Math.max(...gaps.map(([, d]) => Math.abs(d)));
  const limit = [5, 10, 20, 50, 100, 200, 500, 1000].find((s) => s >= worst) || 5000;
  const node = svg("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": t("Difference from the average cell ({v})", { v: number(b.average, "V", 3) }) });
  const write = (x, y, text, anchor, cls = "") => {
    const label = svg("text", { x, y, "text-anchor": anchor, class: cls }); label.textContent = text; node.append(label);
  };
  for (const v of [limit, 0, -limit]) {
    const y = mid - reach * v / limit;
    node.append(svg("line", { x1: L, x2: W, y1: y, y2: y, class: v ? "" : "zero" }));
    write(L - 8, y + 4, number(v, v ? "mV" : "", 0, true), "end");
  }
  const slot = (W - L) / gaps.length, bar = Math.min(24, slot * 0.6), volts = gaps.map((g) => g[2]);
  const high = volts.indexOf(Math.max(...volts)), low = volts.indexOf(Math.min(...volts));
  gaps.forEach(([n, d, v], i) => {
    const x = L + slot * (i + 0.5), h = reach * Math.abs(d) / limit, r = Math.min(4, h), up = d > 0;
    if (h >= 1) {
      const s = up ? -1 : 1, end = mid + s * h, left = x - bar / 2, right = x + bar / 2;
      node.append(svg("path", { class: up ? "above" : "below",
        d: `M${left} ${mid}V${end - s * r}Q${left} ${end} ${left + r} ${end}H${right - r}Q${right} ${end} ${right} ${end - s * r}V${mid}Z` }));
    }
    write(x, H - 6, n, "middle");
    if (high !== low && (i === high || i === low)) write(x, up ? mid - h - 6 : mid + h + 14, number(d, "", 1, true), "middle", "label");
    const zone = svg("rect", { x: x - slot / 2, y: T, width: slot, height: H - T - B, fill: "transparent" });
    const tip = svg("title"); tip.textContent = `${t("Cell {n}", { n })}\n${number(v, "V", 3)}\n${number(d, "mV", 1, true)}`;
    zone.append(tip); node.append(zone);
  });
  return node;
}
function cellsCard(b) {
  if (!b.cells.length) return null;
  const volts = b.cells.map((c) => c[1]), high = Math.max(...volts), low = Math.min(...volts);
  return card(t("Cells"), el("div", { class: "muted" }, t("Difference from the average cell ({v})", { v: number(b.average, "V", 3) })),
    el("div", { class: "scroll" }, cellChart(b)), el("div", { class: "cells" }, b.cells.map(([n, v]) => figure(
      t("Cell {n}", { n }) + (high === low ? "" : v === high ? " ▲" : v === low ? " ▼" : ""), number(v, "V", 3)))));
}
function wiresCard(b) {
  const wires = b.runtime.wire_resistances;
  if (!wires) return null;
  const bad = (n) => (b.runtime.wire_alarms || 0) >>> (n - 1) & 1;
  return card(t("Balancing wire resistances"), el("div", { class: "cells" }, b.cells.map(([n]) =>
    figure(t("Cell {n}", { n }) + (bad(n) ? ` – ${t("in alarm")}` : ""), number(1000 * wires[n - 1], "mΩ")))));
}
function statusCards(b) {
  const r = b.runtime, info = b.info, bit = (n) => onOff(r.outputs === undefined ? null : r.outputs >> n & 1);
  const balancing = onOff(r.balancing) + (r.balancing ? ` (${number(Math.abs(r.balance_current || 0), "A", 2)})` : "");
  const phase = ["Bulk", "Absorption", "Float"][r.charge_phase] ?? "–", type = r.battery_type;
  const rows = [[t("RS485 address"), String(b.address)],
    [t("Battery type"), type === undefined ? "–" : t(names.battery_types[type] ?? String(type))]];
  if (Object.keys(info).length) rows.push([t("Model"), info.model || "–"], [t("Firmware"), info.firmware || "–"],
    [t("Hardware"), info.hardware || "–"], [t("Serial number"), info.serial || "–"], [t("Power-ons"), number(info.power_ons)]);
  return el("div", { class: "grid" },
    card(t("Status"), pairs([[t("Charge allowed"), onOff(r.charge_on)], [t("Discharge allowed"), onOff(r.discharge_on)],
      [t("Balancing"), balancing], [t("Heating"), onOff(r.heating)], [t("Precharge"), onOff(r.precharge)],
      [t("Charger plugged in"), onOff(r.charger_plugged)], [t("Parallel current limiter"), onOff(r.limiter_on)],
      [t("Buzzer"), bit(0)], [t("Dry contact {n}", { n: 1 }), bit(1)], [t("Dry contact {n}", { n: 2 }), bit(2)],
      [t("Charge phase"), t(phase)], [t("Cycles"), number(r.cycles)], [t("Cycled amp-hours"), number(r.cycle_capacity, "Ah")],
      [t("State of health"), number(r.soh, "%")], [t("Running for"), duration(r.uptime)],
      [t("Total running time"), duration(r.total_uptime)]])),
    el("div", {}, card(t("Temperatures"), pairs(b.temperatures.map(([key, v]) =>
      [key === "temp_mos" ? t("MOS") : t("Probe {n}", { n: key.at(-1) }), number(v, "°C", 1)]))),
    card(t("Identity"), pairs(rows), Object.keys(info).length ? null
      : el("p", { class: "muted" }, t("A listened bus does not carry this information.")))));
}
const mayChange = (b) => b.changeable && !state.read_only && !busy;
function settingsTable(b, rows) {
  return el("table", {}, el("tbody", {}, rows.filter(([key]) => key in b.settings).map(([key, name, unit, decimals]) => {
    const secret = names.secret.includes(key), value = b.settings[key];
    const text = secret ? passwords[b.id]?.[key] ?? (value ? HIDDEN : "–") : valueText(value, unit, decimals);
    return el("tr", {}, el("td", {}, t(name, { n: key.split("_").at(-1) })), el("td", { class: "value" }, text),
      state.read_only ? null : el("td", { class: "act" }, el("button", { type: "button", class: "link", disabled: !mayChange(b),
        "aria-label": `${t("Change")} – ${settingName(key)}`, onclick: () => askChange(b, key) }, "✎")));
  })));
}
function whyNot(b) {
  if (state.read_only) return t("Read only mode: nothing can be changed. It is turned off in the Configuration tab of the app.");
  if (!b.asked) return t("Nothing can be changed through the bus between the BMS, only on a BMS's own port.");
  return whyLocked(b);
}
function whyLocked(b) {
  if (b.changeable) return null;
  if (!b.asked) return t("Nothing can be changed through the bus between the BMS, only on a BMS's own port.");
  if (b.locked === "soon") return t("Locked for {s} more seconds, to make sure that no other master is on this connection.", { s: b.unlocks_in });
  if (b.locked === "master") return t("Locked: another master is asking on this channel. Unplug the link to the other BMS, then restart this app.");
  if (b.locked === "several") return t("Locked: several BMS answer on this channel. It must lead to a single one, on its own port.");
  return t("Locked: the BMS does not answer any more.");
}

/* ---- pages ---- */
function overview() {
  const parts = [];
  if (!state.channels.length) parts.push(card("", alertLine("warning", t("No channel is configured. Add those of your converter in the Configuration tab of the app."))));
  else if (!state.batteries.length) parts.push(card("", el("p", { class: "muted" }, t("No battery has answered yet."))));
  if (!state.mqtt) parts.push(card("", alertLine("warning", t("Not connected to MQTT: Home Assistant does not receive the values."))));
  if (state.bank) parts.push(card(t("Total, batteries in parallel"), headline(state.bank)));
  else if (state.batteries.length > 1) parts.push(el("p", { class: "muted" }, t("Total unavailable: a battery is no longer up to date.")));
  parts.push(el("div", { class: "grid" }, state.batteries.map((b) => card([b.name, el("small", {}, freshness(b))],
    headline(ofBattery(b, figure(t("Cell spread"), number(b.spread === null ? null : 1000 * b.spread, "mV")))), alarmLines(b),
    el("div", { class: "buttons" }, el("button", { type: "button", onclick: () => open(b.id) }, t("Details")))))));
  if (state.channels.length) parts.push(card(t("Channels"), table(["Channel", "Connected to", "State"], state.channels.map((c) =>
    [[c.name, c.address].filter(Boolean).join(" · "), t(c.bus ? "Bus, listened only" : "One BMS"), t(c.state)]))));
  return parts;
}
function batteryPage(b) {
  const note = whyNot(b), can = mayChange(b), log = logs[b.id];
  const locked = whyLocked(b), why = locked && el("p", { class: "muted" }, locked);
  const known = b.settings.bluetooth_password !== undefined;
  return [card([b.name, el("small", {}, freshness(b))], headline(ofBattery(b)), alarmLines(b)),
    cellsCard(b), wiresCard(b), statusCards(b),
    note && el("p", { class: "muted" }, note),
    folded("settings", t("Settings"), settingsTable(b, names.settings)),
    Object.keys(b.info).length ? folded("naming", t("Names, passwords and protocols"),
      known && el("button", { type: "button", onclick: () => togglePasswords(b) }, t(passwords[b.id] ? "Hide" : "Show the passwords")),
      settingsTable(b, names.naming)) : null,
    folded("offsets", t("Connection resistances between cells"), settingsTable(b, names.offsets)),
    state.read_only ? null : folded("commands", t("Commands"), why, el("div", { class: "buttons" },
      Object.entries(names.commands).map(([name, [label, effect]]) => el("button", { type: "button", disabled: !can,
        title: t(effect), onclick: () => askCommand(b, name) }, t(label))),
      el("button", { type: "button", disabled: !can, onclick: () => askFirmware(b) }, t("Update the firmware…")))),
    folded("log", t("Log of the BMS"), why?.cloneNode(true), el("button", { type: "button", disabled: !b.changeable || busy, onclick: () => readLog(b) },
      t("Read the log")), log && logTables(log)),
    folded("readings", t("Other readings"), pairs(names.readings.filter(([k]) => k in b.runtime || k in b.info)
      .map(([k, name, unit, decimals]) => [t(name), valueText(b.runtime[k] ?? b.info[k], unit, decimals)])))];
}
function logTables(log) {
  const states = ["Charge", "Discharge", "Balancing", "Heating"];
  const rows = log.records.map((r) => {
    const on = r.voltage > 0, felt = r.hottest || r.coldest || r.mos; // zeros: nothing had been measured yet
    return [moment(r.clock), event(r.code), on ? number(r.voltage, "V", 2) : "–", on ? number(r.current, "A", 1, true) : "–",
      `${number(r.remaining, "", 1)} / ${number(r.capacity, "Ah", 1)}`,
      on ? `${number(r.lowest, "V", 3)} (${r.lowest_cell + 1})` : "–", on ? `${number(r.highest, "V", 3)} (${r.highest_cell + 1})` : "–",
      felt ? `${number(r.coldest)} / ${number(r.hottest, "°C")}, ${t("MOS")} ${number(r.mos, "°C")}` : "–",
      states.filter((_, n) => r.states >> n & 1).map((s) => t(s)).join(", ") || "–"];
  });
  if (!rows.length && !log.events.length) return el("p", { class: "muted" }, t("The log is empty."));
  return [rows.length ? table(["When", "Event", "Voltage", "Current", "Remaining", "Lowest cell", "Highest cell", "Temperatures", "Status"], rows) : null,
    log.events.length ? table(["When", "Last events"], log.events.map((e) =>
      [t("{d} ago", { d: duration(Math.max(0, log.now - e.uptime)) }), event(e.code)])) : null];
}
function activityPage() {
  const page = activity.page;
  const filter = el("div", { class: "buttons" }, ["", ...names.categories].map((c) => el("button", { type: "button",
    class: activity.category === c ? "primary" : "", onclick: () => { activity = { category: c, before: [], page: null }; loadActivity(); } }, c ? t(c) : t("All"))));
  const about = (e) => {
    const d = e.details, list = e.event.startsWith("alarm") ? names.alarms : names.warnings;
    const reason = d.outcome ? OUTCOMES[d.outcome] : d.reason && (REASONS[d.reason] ?? d.reason);
    return [d.bit !== undefined && (list[d.bit] ? t(list[d.bit]) : t("Unknown alarm (bit {n})", { n: d.bit })),
      d.key && settingName(d.key) + (d.new !== undefined ? ` : ${settingText(d.key, d.old)} → ${settingText(d.key, d.new)}` : ""),
      d.command && names.commands[d.command] && t(names.commands[d.command][0]) + (d.value ? ` ${number(d.value, "", 3)}` : ""),
      d.version, d.channel, reason && t(reason)].filter(Boolean).join(" · ");
  };
  const when = (at) => new Intl.DateTimeFormat(language, { dateStyle: "short", timeStyle: "medium" }).format(new Date(at));
  return card(t("Activity"), filter, !page ? null : page.entries.length ? table(["When", "Event", "Battery", "Details", "By"], page.entries.map((e) =>
    [when(e.at), e.level === "info" ? t(e.event) : el("span", { class: `alert ${e.level}` }, t(e.event)), e.battery || "–", about(e), e.details.by || "–"]))
    : el("p", { class: "muted" }, t("Nothing yet.")),
  el("div", { class: "buttons" }, el("button", { type: "button", disabled: !activity.before.length, onclick: () => { activity.before = []; loadActivity(); } }, t("Newest")),
    el("button", { type: "button", disabled: !page?.next, onclick: () => { activity.before.push(page.next); loadActivity(); } }, t("Older"))));
}

/* ---- what became of a request ---- */
const REASONS = {
  read_only: "Read only mode: nothing can be changed. It is turned off in the Configuration tab of the app.",
  unknown_battery: "Unknown battery.", busy: "Nothing was sent: a firmware update is in progress.",
  bus: "Nothing was sent: this battery is only heard on the bus, where nothing may be sent.",
  not_ready: "Nothing was sent: the BMS is not ready for a change. Try again in a moment.",
  firmware_gone: "Choose the file again.", unsuitable: "Nothing was sent: this firmware does not suit this BMS.",
  invalid: "Nothing was sent: this value is not valid.",
};
const OUTCOMES = {
  done: "The BMS accepted the command.", accepted: "The BMS accepted it, but does not let this value be read back.",
  not_sent: "Nothing was sent: the BMS is not alone on this connection, or was lost.",
  moved: "Nothing was sent: this setting has changed meanwhile.",
  invalid: "Nothing was sent: this value conflicts with another setting of the BMS.", refused: "The BMS refused.",
  unsupported: "This BMS does not allow it: its firmware has no such command.",
  unchanged: "The BMS did not take it. The old value is still there.",
  different: "The BMS now has another value than the one asked for. Check it.",
  sent: "Sent. The BMS did not answer, which is expected when it restarts or switches off.",
  unknown: "Sent, but the BMS does not answer. Check it.",
  broken: "Interrupted: the BMS may have no working firmware. Do not use this battery before it has been checked.",
  incomplete: "The new version is running, but the BMS did not confirm the whole file. Do not use this battery before you have installed the same file again.",
};
const LEVELS = { done: "good", accepted: "good", sent: "good", unknown: "critical", different: "critical", broken: "critical", incomplete: "critical" };
function say(level, text) { message = text ? { level, text } : null; showNotice(); }
function showNotice() {
  const flash = state?.flash, box = $("notice");
  if (flash && !flash.outcome) {
    const bar = el("progress", { max: flash.total || 1 });
    bar.value = flash.sent;
    box.replaceChildren(alertLine("warning", `${flash.battery} – ${t("Update in progress. Switch nothing off and unplug nothing.")}`), bar);
  } else if (message) {
    box.replaceChildren(alertLine(message.level, message.text), el("button", { type: "button", class: "link", onclick: () => say() }, "OK"));
  }
  box.hidden = !(flash && !flash.outcome) && !message;
}
async function call(path, body) {
  const raw = body instanceof Blob;
  const answer = await fetch(path, body === undefined ? { cache: "no-store" } : { method: "POST",
    headers: { "X-Requested-With": "jk-bms", "Content-Type": raw ? "application/octet-stream" : "application/json" },
    body: raw ? body : JSON.stringify(body) });
  const data = await answer.json();
  if (!answer.ok) throw new Error(REASONS[data.error] ?? "The app does not answer.");
  return data;
}
async function act(waiting, what, path, body, done = OUTCOMES.done) {
  busy = true; say("warning", t(waiting)); draw();
  let answer = null;
  try {
    answer = await call(path, body);
    say(LEVELS[answer.outcome] ?? "warning", `${what}. ${t(answer.outcome === "done" ? done : OUTCOMES[answer.outcome])}`);
  } catch (error) { say("critical", `${what}. ${t(error.message)}`); }
  busy = false;
  await refresh();
  return answer;
}
async function readLog(b) {
  const answer = await act("Reading the log…", t("Log of the BMS"), "api/log", { battery: b.id }, "Read.");
  if (answer?.records) { logs[b.id] = { ...answer, now: b.runtime.total_uptime || 0 }; draw(); }
}
async function togglePasswords(b) {
  if (passwords[b.id]) delete passwords[b.id];
  else try { passwords[b.id] = await call("api/passwords", { battery: b.id }); } catch (error) { say("critical", t(error.message)); }
  draw();
}

/* ---- dialogs ---- */
function dialog(title, body, action, run) {
  const box = $("dialog"), go = el("button", { type: "button", class: "primary" }, action);
  const cancel = el("button", { type: "button", onclick: () => box.close() }, t("Cancel"));
  go.addEventListener("click", () => { box.close(); run(); });
  box.replaceChildren(el("h2", {}, title), ...body, el("div", { class: "buttons" }, cancel, go));
  box.showModal(); cancel.focus();
  return go;
}
function problem(b, key, value) {
  const limits = names.limits[key];
  if (limits.kind === "text") return value.length >= limits.shortest && value.length <= limits.longest
    && (limits.digits ? /^\d*$/ : /^[ -~]*$/).test(value) ? null : { range: true };
  if (limits.kind !== "number") return null;
  if (!Number.isFinite(value) || value < limits.low || value > limits.high) return { range: true };
  for (const chain of [...names.chains, b.heating ?? []]) for (let i = 0; i < chain.length - 1; i++) {
    const [low, high] = [chain[i], chain[i + 1]], at = b.settings;
    if (key === low && at[high] != null && value >= at[high]) return { text: "Must stay below “{n}” ({v}).", other: high };
    if (key === high && at[low] != null && value <= at[low]) return { text: "Must stay above “{n}” ({v}).", other: low };
  }
  return null;
}
function caution(b, key, value) {
  if (["charge_enabled", "discharge_enabled"].includes(key) && !value)
    return t("The battery will stop charging or supplying. If nothing else feeds your installation, it goes off.");
  if (key === "balance_enabled" && !value) return t("The cells will slowly drift apart.");
  if (key === "switch_1" && value) return t("The battery will no longer be protected against heat and cold.");
  if (key === "nominal_capacity") return t("The state of charge is worked out from this capacity.");
  if (key === "cell_count") return t("With a number other than that of the wired cells, the BMS stops the battery.");
  if (key === "device_address") return t("The other BMS and this application find it by its address. On PB models, the switches on the BMS set it.");
  if (["uart1_protocol", "uart2_protocol"].includes(key)) return t("With another protocol, this application may no longer reach the BMS through that port.");
  if (["can_protocol", "switch_3"].includes(key)) return t("The inverter reads the battery through this port: a wrong choice cuts it off.");
  if (names.secret.includes(key)) return t("Write it down first: it is asked for in the smartphone application.");
  if (key.startsWith("wire_offset_")) return t("The BMS corrects the voltage of this cell with it: a wrong value misleads its protections.");
  const amps = 10 * (/\d+S(\d+)P/.exec(b.info.model || "")?.[1] ?? 0);
  if (["charge_ocp", "discharge_ocp"].includes(key) && amps && value > amps) return t("This model is made for {a}.", { a: number(amps, "A") });
  return "";
}
function askChange(b, key) {
  const limits = names.limits[key], old = b.settings[key], unit = rowOf(key)[2], secret = names.secret.includes(key);
  let input, accepted = "";
  if (limits.kind === "switch" || limits.kind === "choice") {
    const offered = limits.offered ? b.info[limits.offered] : 0;
    const values = limits.kind === "switch" ? [0, 1] : [...names.choices[limits.names].keys()].filter((v) => !offered || offered >>> v & 1 || v === old);
    if (limits.kind === "choice" && old != null && !values.includes(old)) values.push(old);
    input = el("select", {}, values.map((v) => el("option", { value: v }, settingText(key, v))));
    input.value = limits.kind === "switch" ? Number(!old) : old;
  } else if (limits.kind === "text") {
    input = el("input", { type: "text", maxlength: limits.longest, autocomplete: "off", spellcheck: "false" });
    input.value = secret ? "" : old ?? "";
    accepted = limits.digits ? t("Year, month and day, two digits each. A BMS that already has a date refuses it.")
      : t("Up to {n} characters, without accents.", { n: limits.longest });
  } else {
    input = el("input", { type: "number", min: limits.low, max: limits.high, step: 10 ** -limits.decimals, inputmode: "decimal" });
    input.value = old ?? limits.low;
    accepted = t("Accepted: {a} to {b}", { a: settingText(key, limits.low), b: settingText(key, limits.high) });
  }
  const read = () => limits.kind === "text" ? input.value.trim()
    : limits.kind === "number" ? (input.value === "" ? NaN : Number(Number(input.value).toFixed(limits.decimals))) : Number(input.value);
  const note = el("div");
  const go = dialog(settingName(key), [el("p", { class: "muted" }, `${b.name} · ${t("Current value")} : ${settingText(key, old)}`),
    el("label", {}, t("New value") + (unit && limits.kind === "number" ? ` (${unit})` : ""), input),
    accepted && el("p", { class: "muted" }, accepted), note], t("Continue…"), () => confirmChange(b, key, old, read()));
  const check = () => {
    const wrong = problem(b, key, read()), careful = caution(b, key, read());
    note.replaceChildren(...(wrong?.text ? [alertLine("critical", t(wrong.text, { n: settingName(wrong.other), v: settingText(wrong.other, b.settings[wrong.other]) }))]
      : careful ? [alertLine("warning", careful)] : []));
    go.disabled = Boolean(wrong) || (!secret && read() === old);
  };
  input.addEventListener("input", check);
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !go.disabled) { e.preventDefault(); go.click(); } });
  check(); input.focus();
}
function confirmChange(b, key, old, value) {
  const secret = names.secret.includes(key), what = `${settingName(key)} : ${settingText(key, old)} → ${secret ? HIDDEN : settingText(key, value)}`;
  // a password is shown once, before it is sent, so that a slip can be seen
  const shown = secret ? `${settingName(key)} : ${settingText(key, old)} → “${value}”` : what;
  dialog(b.name, [el("p", {}, t("Change this setting on the BMS?")), el("p", {}, el("b", {}, shown))], t("Change it"), () => {
    delete passwords[b.id];
    act("Changing the setting…", what, "api/change", { battery: b.id, key, new: value, ...(secret ? {} : { old: old ?? null }) },
      "Changed, and read back from the BMS.");
  });
}
function askCommand(b, name) {
  const [label, effect] = names.commands[name], measure = names.calibrations[name];
  const send = (value) => dialog(`${t(label)} – ${b.name}`, [el("p", {}, t(effect)), value && el("p", {}, el("b", {}, number(value, measure[0], 3)))],
    t("Send the command"), () => act("Sending the command…", t(label), "api/command", { battery: b.id, name, value }));
  if (!measure) { send(); return; }
  const [unit, low, high, step] = measure;
  const input = el("input", { type: "number", min: low, max: high, step, inputmode: "decimal" });
  input.value = Math.abs(b.runtime[name === "calibrate_voltage" ? "voltage" : "current"] || 0);
  const go = dialog(`${t(label)} – ${b.name}`, [el("p", {}, t(effect)), el("label", {}, t("Value measured with a meter, in {u}", { u: unit }), input)],
    t("Continue…"), () => send(Number(input.value)));
  const check = () => { go.disabled = !(input.value !== "" && Number(input.value) >= low && Number(input.value) <= high); };
  input.addEventListener("input", check); check(); input.focus();
}
const OBJECTIONS = { model: "This file is for another model than this BMS.", series: "This file is for another hardware series than this BMS.",
  older: "This version is not newer than the one in the BMS.", expired: "JK gave this file an expiry date, now past." };
const LOSES_SETTINGS = "With this version, the BMS will lose ALL its settings: it does not accept its present heating temperatures, and replaces everything by JK's own settings for LTO cells: 40 Ah, 2.7 V per cell. Write yours down first, also unplug the CAN cable of the inverter, and put them all back before using the battery again.";
function askFirmware(b) {
  let file = null;
  const input = el("input", { type: "file", accept: ".jkbms" }), result = el("div");
  const force = el("input", { type: "checkbox" }), ready = el("input", { type: "checkbox" });
  const forceLine = el("label", { class: "check", hidden: true }, force, t("Install it all the same"));
  const go = dialog(`${t("Firmware update")} – ${b.name}`, [
    el("p", {}, t("In the BMS: {m}, version {v}", { m: b.info.model || "–", v: b.info.firmware || "–" })), el("label", {}, t("Choose a file…"), input), result, forceLine,
    alertLine("critical", [t("If it is interrupted, the BMS can be left without a program. It then has to be opened to be repaired. During the update the battery is not protected."),
      t("Through a network converter this has never been tried on a real BMS: a USB adapter is safer."),
      t("Home Assistant must not stop, update or back up this app meanwhile, nor be restarted.")].join(" ")),
    el("label", { class: "check" }, ready, t("The battery is isolated from the installation, and neither the converter nor the wiring will be touched"))],
  t("Install"), async () => {
    try { await call("api/flash", { battery: b.id, token: file.token, force: force.checked, isolated: ready.checked }); say(); await refresh(); }
    catch (error) { say("critical", t(error.message)); }
  });
  const check = () => { go.disabled = !(file?.valid && ready.checked && file.objections.every(([, waivable]) => waivable && force.checked)); };
  for (const box of [force, ready]) box.addEventListener("change", check);
  input.addEventListener("change", async () => {
    file = null; force.checked = false; check();
    if (!input.files[0]) return;
    try { file = await call(`api/firmware?battery=${encodeURIComponent(b.id)}`, input.files[0]); } catch { file = { valid: false }; }
    const found = file.objections ?? [], waivable = found.length && found.every(([, w]) => w);
    result.replaceChildren(...(file.valid ? [alertLine(found.length ? (waivable ? "warning" : "critical") : "good",
      t("In the file: {m}, version {v}, {d}", { m: file.model, v: file.version, d: file.built })), ...found.map(([k]) => el("p", {}, t(OBJECTIONS[k]))),
      file.loses_settings && (!found.length || waivable) && alertLine("critical", t(LOSES_SETTINGS))].filter(Boolean)
      : [alertLine("critical", t("This is not a JK firmware file, or it is damaged."))]));
    forceLine.hidden = !waivable; check();
  });
  check();
}

/* ---- running ---- */
function open(name) { tab = name; passwords = {}; if (tab === "activity") loadActivity(); draw(); scrollTo(0, 0); }
async function loadActivity() {
  const query = new URLSearchParams();
  if (activity.category) query.set("category", activity.category);
  if (activity.before.length) query.set("before", activity.before.at(-1));
  try { activity.page = await call(`api/activity?${query}`); draw(); } catch (error) { say("critical", t(error.message)); }
}
function draw() {
  if (!names || !state) return;
  document.documentElement.lang = language;
  $("version").textContent = `v${names.version}`;
  $("mode").textContent = t(state.read_only ? "Read only" : "Changes allowed"); $("mode").hidden = false;
  $("language").textContent = language === "fr" ? "EN" : "FR"; $("language").title = t("Language");
  const dark = document.documentElement.dataset.theme === "dark";
  $("theme").textContent = dark ? "☀" : "☾"; $("theme").title = t(dark ? "Light theme" : "Dark theme");
  const battery = state.batteries.find((b) => b.id === tab);
  if (!battery && tab !== "activity") tab = "overview";
  $("tabs").replaceChildren(...[["overview", t("Overview")], ...state.batteries.map((b) => [b.id, b.name]), ["activity", t("Activity")]].map(([id, name]) =>
    el("button", { type: "button", "aria-current": tab === id ? "page" : null, onclick: () => open(id) }, name)));
  const focused = document.activeElement?.getAttribute("aria-label");
  const scrolled = [...document.querySelectorAll(".scroll")].map((node) => node.scrollLeft);
  $("main").replaceChildren(...[battery ? batteryPage(battery) : tab === "activity" ? activityPage() : overview()].flat(9).filter(Boolean));
  if (focused) document.querySelector(`[aria-label="${CSS.escape(focused)}"]`)?.focus();
  document.querySelectorAll(".scroll").forEach((node, i) => { node.scrollLeft = scrolled[i] ?? 0; });
  showNotice();
}
let pressed = false; // redrawing between press and release would lose the click
addEventListener("pointerdown", () => { pressed = true; });
for (const end of ["pointerup", "pointercancel"]) addEventListener(end, () => setTimeout(() => { pressed = false; }, 50));
const inUse = () => pressed || !getSelection().isCollapsed;
async function refresh() {
  try {
    names ??= await call("api/catalogue");
    state = await call("api/state");
    if (message?.text === t("The app does not answer.")) message = null;
    const flash = state.flash;
    if (flash?.outcome && flashShown === "running") {
      const done = { done: `${t("Done: version {v} is running.", { v: flash.version })} ${t("Check all its settings before using the battery again.")}`, unchanged: t("The BMS did not start it. Its former firmware is still running."), invalid: t("Nothing was sent: this firmware does not suit this BMS.") };
      message = { level: LEVELS[flash.outcome] ?? "warning", text: `${t("Firmware update")}. ${done[flash.outcome] ?? t(OUTCOMES[flash.outcome])}` };
    }
    flashShown = flash ? (flash.outcome ? "ended" : "running") : null;
    if (tab !== "activity" && !inUse()) draw(); else showNotice();
  } catch { say("critical", t("The app does not answer.")); }
}
const setTheme = (theme) => { document.documentElement.dataset.theme = theme; };
setTheme(saved("theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
$("theme").addEventListener("click", () => { const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark"; save("theme", next); setTheme(next); draw(); });
$("language").addEventListener("click", () => { language = language === "fr" ? "en" : "fr"; save("language", language); draw(); });
(async function loop() { if (!document.hidden) await refresh(); setTimeout(loop, 1000 * (state?.every ?? 2)); })();
