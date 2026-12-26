const paths = {
  book: "M12 6C9 4 5 4 2 5v14c3-1 7-1 10 1 3-2 7-2 10-1V5c-3-1-7-1-10 1v14",
  menu: "M3 6h18M3 12h18M3 18h18",
  arrow: "M4 12h16m-7-7 7 7-7 7",
  down: "M12 4v16m-7-7 7 7 7-7",
  sprout: "M12 22v-6C12 9 5 9 2 9c0 6 4 8 10 7m0-2C12 6 16 3 22 3c0 7-4 11-10 11",
  pin: "M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  calendar: "M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7 3v4m10-4v4M3 10h18",
  drop: "M12 2C10 6 4.5 11 4.5 15a7.5 7.5 0 0 0 15 0C19.5 11 14 6 12 2ZM8 15q0 3 3 3.5",
  layers: "m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
  rain: "M6 15a4.5 4.5 0 0 1-.4-9 6.5 6.5 0 0 1 12.6 1.5A4 4 0 0 1 19 15m-9-1-1 3m6-3-1 3m-7 2-1 3m6-3-1 3m6-3-1 3",
  flow: "M2 8q2.5-3 5 0t5 0 5 0 5 0M2 13q2.5-3 5 0t5 0 5 0 5 0M2 18q2.5-3 5 0t5 0 5 0 5 0",
  temp: "M9 14V5a3 3 0 1 1 6 0v9a5 5 0 1 1-6 0M12 10v8m6-12h3m-3 4h2",
  chart: "M3 3v18h18M6 15l5-6 4 3 6-8",
  sensor: "M12 22V10m-4 4a6 6 0 0 1 0-9m8 0a6 6 0 0 1 0 9M5 17A10 10 0 0 1 5 2m14 0a10 10 0 0 1 0 15",
  info: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 16v-5m0-4v.2",
  upload: "M12 16V2m-5 5 5-5 5 5M3 15v5q0 1 1 1h16q1 0 1-1v-5",
};
export const icon = (name) =>
  `<svg width="20" height="20" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
export const $ = (selector) => document.querySelector(selector);
export const esc = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
export const label = (value) =>
  ({
    RandomForest: "Random Forest",
    A: "A · Rain",
    B: "B · Rain + irrigation",
    val: "Validation",
    test: "Test",
    R2: "R²",
  })[value] || value.replace("Port", "Port ").replace("cm", " cm");
export const options = (items, selected, name = label) =>
  items
    .map((v) => `<option ${selected === v ? "selected" : ""} value="${esc(v)}">${esc(name(v))}</option>`)
    .join("");
export const select = (id, title, items, selected) =>
  `<label>${title}<select id="${id}">${options(items, selected)}</select></label>`;
export const pct = (v, digits = 1) => (v == null ? "Unavailable" : (v * 100).toFixed(digits) + "%");
export const date = (time) =>
  new Date(time).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
export const clock = (t) => t.slice(11, 16);
export const average = (a) =>
  a.length && a.every(Number.isFinite) ? a.reduce((s, v) => s + v, 0) / a.length : null;
export const total = (a) => (average(a) == null ? null : a.reduce((s, v) => s + v, 0));
export const change = (a, b) => {
  const delta = +((b - a) * 100).toFixed(3);
  return delta === 0 ? "Stable" : `${delta > 0 ? "↑" : "↓"} ${Math.abs(delta)} pp`;
};
export const link = (page, title, kind = "primary") =>
  `<a class="btn ${kind}" href="#${page}">${title} ${icon("arrow")}</a>`;
export const note = (text) => `<div class="note">${icon("info")}<div>${esc(text)}</div></div>`;
export const heading = (tag, title, body) =>
  `<div class="intro"><div class="eyebrow">${tag}</div><h1>${title}</h1><p>${body}</p></div>`;
export const locationLine = (h) =>
  `<div class="location"><span>${icon("pin")} Gallipoli, Italy</span><span>${icon("calendar")} ${date(h.time.at(-1))} · ${clock(h.time.at(-1))}</span></div>`;

export function spark(values) {
  if (!values?.every(Number.isFinite)) return "";
  const low = Math.min(...values),
    high = Math.max(...values);
  const points = values
    .map(
      (v, i) =>
        `${(i * 92) / (values.length - 1)},${high === low ? 19 : 30 - (26 * (v - low)) / (high - low)}`,
    )
    .join(" ");
  return `<svg class="spark" viewBox="0 0 92 36" aria-hidden="true"><polygon points="0,36 ${points} 92,36" fill="currentColor" opacity=".1"/><polyline points="${points}" stroke="currentColor" stroke-linejoin="round" stroke-width="1.8" fill="none"/></svg>`;
}

export function cards(h, depths) {
  const [upper, lower] = Object.values(depths).map((ports) =>
    h.time.map((_, i) => average(ports.map((p) => h[p]?.[i]))),
  );
  const rain = total(h.rain_15min),
    temp = h.air_temp_avg_15min?.at(-1);
  const stats = [
    ["drop", "Soil moisture · 30 cm", pct(upper.at(-1)), upper],
    ["layers", "Soil moisture · 60 cm", pct(lower.at(-1)), lower],
    ["rain", "Rainfall · 24 h", rain == null ? "Unavailable" : rain.toFixed(1) + " mm", h.rain_15min],
    [
      "temp",
      "Air temperature",
      temp == null ? "Unavailable" : temp.toFixed(1) + " °C",
      h.air_temp_avg_15min,
    ],
  ];
  return `<div class="stats">${stats.map(([glyph, title, value, values]) => `<article class="stat ${glyph}"><div><span class="tile">${icon(glyph)}</span>${title}</div><div><strong>${value}</strong>${spark(values)}</div></article>`).join("")}</div>`;
}
