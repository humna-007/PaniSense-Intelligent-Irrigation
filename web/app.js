import {
  $,
  icon,
  esc,
  link,
  heading,
  note,
  locationLine,
  label,
  select,
  options,
  average,
  pct,
  date,
  clock,
  cards,
  change,
  total,
} from "./ui.js";
import { chart, clearChart } from "./charts.js";

const main = $("#app");
let data, result, active, metricData, pendingRequest;
let routeId = 0,
  runId = 0;
const state = { depth: "30cm", port: "Port1", model: "RandomForest", setting: "B" };
const metrics = { ...state, split: "test", metric: "RMSE" };

async function api(path, body) {
  const response = await fetch(
    "/api/" + path,
    body
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
      : {},
  );
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "Server unavailable.");
  return payload;
}

function overview() {
  return `<section class="hero"><div class="wrap"><div class="eyebrow">${icon("sprout")} Precision irrigation</div>
    <h1>Smarter irrigation,<br><span>rooted in data.</span></h1>
    <p>Track soil moisture at two depths and forecast how it will change over the next 48 hours.</p>
    <div class="actions">${link("dashboard", "Open dashboard")}<a class="btn subtle" href="#how">How it works ${icon("down")}</a></div>
  </div></section>
  <section class="wrap snapshot"><div class="row"><h2>Field snapshot</h2>${data.history ? locationLine(data.history) : ""}</div>
    ${data.unavailable ? note(data.unavailable) : cards(data.history, data.depths)}
    <div class="caption">Historical measurements · Moisture is the average of three sensors per depth.</div>
  </section>
  <section class="how" id="how"><div class="wrap"><div class="eyebrow">How it works</div><h2>From soil readings to forecasts</h2>
    <div class="steps">${[
      ["sensor", "Measure", "Six ports record soil water content at 30 and 60 cm every 15 minutes."],
      [
        "layers",
        "Build a history",
        "Each forecast starts with 24 hours of continuous moisture and rainfall readings. Setting B adds irrigation flow.",
      ],
      [
        "chart",
        "Predict",
        "Compare four models at 1, 6, 24 and 48 hours. Check the predictions against later observations when available.",
      ],
    ]
      .map(
        ([i, title, body]) =>
          `<article><span class="tile">${icon(i)}</span><h3>${title}</h3><p>${body}</p></article>`,
      )
      .join("")}</div>
    ${link("forecast", "Run a forecast")}</div></section>`;
}

function dashboard() {
  const h = data.history;
  const ports = Object.values(data.depths).flat();
  const flow = h.irrigation_flow_ls?.at(-1);
  main.innerHTML = `<div class="wrap page">${heading("Historical data", "Field dashboard", "The most recent complete 24 hours of field observations.")}
    <div class="row">${locationLine(h)}${link("forecast", "New forecast")}</div>${cards(h, data.depths)}
    <div class="grid"><section class="panel"><div class="row"><h2>Soil moisture</h2>${select("series", "View", ["Depth averages", ...Object.keys(data.depths)])}</div>
      <div id="history"></div><div class="caption">15-minute readings · Per-depth averages use three ports each.</div></section>
      <section class="panel"><h2>Sensor readings</h2>${ports.map((p) => `<div class="pair">${label(p)} · ${label(depthOf(p))}<b>${pct(h[p].at(-1))}</b></div>`).join("")}
      <div class="pair">Irrigation flow <b>${flow == null ? "Unavailable" : flow.toFixed(2) + " L/s"}</b></div></section></div>
    <div class="panel row"><div><h2>Moisture outlook</h2><p id="outlook" role="status"></p></div>${link("irrigation", "Review irrigation", "outline")}</div></div>`;
  function redraw() {
    const ports = data.depths[$("#series").value];
    const series = ports
      ? ports.map((p) => ({ name: label(p), values: h[p] }))
      : Object.entries(data.depths).map(([d, ps]) => ({
          name: label(d),
          values: h.time.map((_, i) => average(ps.map((p) => h[p][i]))),
        }));
    chart($("#history"), h.time.map(clock), series, h.time);
  }
  $("#series").onchange = redraw;
  redraw();
  defaultForecast($("#outlook"));
}

function depthOf(port) {
  return Object.keys(data.depths).find((d) => data.depths[d].includes(port));
}

function summary(r) {
  const start = r.history[r.port].at(-1),
    end = r.points.at(-1).value;
  return `${label(r.model)} · ${label(r.port)} · ${label(depthOf(r.port))} · Setting ${r.setting}<br>
    ${pct(start, 2)} at ${clock(r.time)} on ${date(r.time)} → ${pct(end, 2)} after 48 hours (${change(start, end)}).`;
}

async function defaultForecast(target) {
  const model = data.ready[data.setting].RandomForest.includes("Port1") ? "RandomForest" : "Persistence";
  target.textContent = "Calculating moisture outlook…";
  try {
    const r = await api("forecast", { model, setting: data.setting, port: "Port1" });
    target.innerHTML = summary(r);
    return r;
  } catch (e) {
    target.textContent = e.message;
  }
}

function pointTable(r) {
  const start = r.history[r.port].at(-1);
  return `<div class="scroll"><table><thead><tr><th>Horizon</th><th>Forecast</th><th>Change</th><th>Observed</th></tr></thead><tbody>
    ${r.points.map((p) => `<tr><th>+${p.horizon}</th><td>${pct(p.value, 3)}</td><td>${change(start, p.value)}</td><td>${pct(p.actual, 3)}</td></tr>`).join("")}
  </tbody></table></div><div class="caption">Change in percentage points (pp) from ${pct(start, 3)}. Observations require a later reading in the same continuous block.</div>`;
}

function dryWarning(r) {
  const w = r.recommendation;
  if (!w) return "";
  const when = w.horizons.length ? `forecast at ${w.horizons.join(", ")}` : "current reading only";
  const text = w.risk
    ? `Dry-soil risk (${when}): below ${pct(r.threshold, 2)}. Consider checking the field and irrigating.`
    : `No dry-soil risk: current and forecast moisture stay above ${pct(r.threshold, 2)}.`;
  return note(`${text} Experimental limit (20th percentile of training data), not an agronomic threshold.`);
}

function renderResult(r) {
  const host = $("#result");
  if (!host) return;
  host.innerHTML = `<div class="eyebrow">${r.custom ? "Imported readings" : "Gallipoli · Historical"}</div>
    <h2>Moisture forecast</h2><p>${summary(r)}</p>${dryWarning(r)}<div id="prediction"></div>${pointTable(r)}
    ${r.model === "Persistence" ? note("Persistence carries the most recent reading forward at all four horizons.") : ""}
    ${link("irrigation", "Review irrigation", "subtle")}`;
  const start = r.history[r.port].at(-1);
  const lines = [{ name: "Forecast", values: [start, ...r.points.map((p) => p.value)] }];
  if (r.points.some((p) => p.actual != null))
    lines.push({ name: "Observed", values: [start, ...r.points.map((p) => p.actual)] });
  chart(
    $("#prediction"),
    ["Start", ...r.points.map((p) => "+" + p.horizon)],
    lines,
    [r.time, ...r.points.map((p) => p.time)],
    true,
  );
}

function selectors(s) {
  return (
    select("setting", "Input setting", data.settings, s.setting) +
    `<div class="duo">${select("depth", "Depth", Object.keys(data.depths), s.depth)}${select("port", "Sensor", data.depths[s.depth], s.port)}</div>`
  );
}

function bindFilters(s, keys, callback) {
  for (const key of keys)
    $("#" + key).onchange = (e) => {
      s[key] = e.target.value;
      if (key === "depth") {
        s.port = data.depths[s.depth][0];
        $("#port").innerHTML = options(data.depths[s.depth], s.port);
      }
      callback(key);
    };
}

function forecast() {
  main.innerHTML = `<div class="wrap page">${heading("Prediction workspace", "Soil moisture forecast", "Choose a 24-hour window to predict moisture at four horizons.")}
    <div class="grid form-grid"><form id="inputs" class="panel"><h2>Forecast inputs</h2>
      ${select("model", "Model", data.models, state.model)}${selectors(state)}
      ${select("source", "Readings", data.history ? ["Field archive", "Import CSV"] : ["Import CSV"], state.source)}
      <div id="archive"><label>Window end date<select id="day"></select></label><label>End time<select id="time"></select></label>
      <button class="text" type="button" id="download">${icon("down")} Download input CSV</button></div>
      <div id="upload"><label>Upload CSV<input type="file" id="csv" accept=".csv,text/csv"></label><div class="caption" id="format"></div></div>
      <div id="hint" class="caption"></div><button class="primary" id="run">Run forecast ${icon("arrow")}</button>
      <div id="changed" role="status" class="caption" hidden>Inputs changed. Run again to update the displayed forecast.</div>
    </form><section class="panel" id="result" aria-live="polite"></section></div></div>`;
  const dates = () => data.dates?.[state.setting] || [];
  function updateTimes() {
    const times = dates().filter((t) => t.startsWith($("#day").value));
    $("#time").innerHTML = options(times, times.includes(state.time) ? state.time : times.at(-1), clock);
    state.time = $("#time").value;
  }
  function resetDates() {
    const days = [...new Set(dates().map((t) => t.slice(0, 10)))].reverse();
    $("#day").innerHTML = options(days, state.time?.slice(0, 10), (v) => date(v + "T00:00"));
    updateTimes();
  }
  function hint() {
    const custom = $("#source").value === "Import CSV";
    $("#upload").hidden = !custom;
    $("#archive").hidden = custom;
    $("#csv").required = custom;
    $("#format").textContent =
      `96 rows, 15 minutes apart. Columns: timestamp, ${state.port}, rain_15min${state.setting === "B" ? ", irrigation_flow_ls" : ""}. Use local times and moisture fractions (0–1).`;
    const trained =
      state.model === "Persistence" || data.ready?.[state.setting][state.model].includes(state.port);
    $("#hint").textContent = trained
      ? "Ready to run · 96 readings"
      : "First run trains locally and may take several minutes. Results are saved for reuse.";
  }
  resetDates();
  hint();
  $("#inputs").addEventListener("change", () => {
    $("#changed").hidden = !result;
  });
  $("#day").onchange = updateTimes;
  bindFilters(state, ["depth", "port", "setting", "model", "source", "time"], (key) => {
    if (key === "setting") resetDates();
    hint();
  });
  $("#download").onclick = async () => {
    const el = $("#download");
    el.disabled = true;
    try {
      const { history: h } = await api("forecast", {
        model: "Persistence",
        port: state.port,
        setting: state.setting,
        time: state.time,
      });
      const keys = [
        ...Object.values(data.depths).flat().sort(),
        "rain_15min",
        ...(state.setting === "B" ? ["irrigation_flow_ls"] : []),
      ];
      const lines = [["timestamp", ...keys], ...h.time.map((t, i) => [t, ...keys.map((k) => h[k][i])])];
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([lines.map((row) => row.join(",")).join("\n")], { type: "text/csv" }),
      );
      a.download = "panisense-input.csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    } catch (e) {
      $("#hint").textContent = e.message;
    } finally {
      el.disabled = false;
    }
  };
  $("#inputs").onsubmit = async (e) => {
    e.preventDefault();
    const request = { model: state.model, port: state.port, setting: state.setting };
    if ($("#source").value === "Import CSV") {
      const file = $("#csv").files[0];
      if (file.size > 120000) {
        $("#hint").textContent = "Please choose a 96-row CSV under 120 kB.";
        return;
      }
      request.csv = await file.text();
    } else request.time = state.time;
    run(request, hint, true);
  };
  if (pendingRequest) run(pendingRequest, hint);
  else if (result) {
    renderResult(result);
    $("#changed").hidden =
      !result.custom &&
      result.model === state.model &&
      result.port === state.port &&
      result.time === state.time &&
      result.setting === state.setting &&
      $("#source").value === "Field archive";
  } else if (
    data.history &&
    $("#source").value === "Field archive" &&
    data.ready[state.setting][state.model].includes(state.port)
  ) {
    run({ model: state.model, port: state.port, setting: state.setting, time: state.time }, hint);
  } else
    $("#result").innerHTML =
      `<h2>Moisture outlook</h2><p>Run a forecast to see the projected change at 1, 6, 24 and 48 hours.</p>${data.unavailable ? note(data.unavailable + " Persistence also works with a CSV alone.") : ""}`;
}

async function run(body, hint, submitted = false) {
  const id = ++runId;
  pendingRequest = body;
  const target = $("#result");
  clearChart();
  const controls = $("#inputs").querySelectorAll("button,input,select");
  controls.forEach((el) => (el.disabled = true));
  $("#changed").hidden = true;
  target.innerHTML = '<p class="busy">Preparing forecast…</p>';
  if (submitted && matchMedia("(max-width: 940px)").matches) target.scrollIntoView({ block: "start" });
  try {
    while (id === runId) {
      const r = await api("forecast", body);
      if (id !== runId) return;
      if (r.points) {
        result = r;
        const cache = data.ready?.[r.setting][r.model];
        if (cache && !cache.includes(r.port)) cache.push(r.port);
        renderResult(r);
        hint();
        return;
      }
      target.innerHTML = `<h2>${label(body.model)} · ${label(body.port)}</h2><p class="busy">${r.status === "queued" ? "Waiting for another training run…" : "Training locally…"}</p>
        <progress value="${r.completed}" max="${r.total}"></progress><p>${r.completed} of ${r.total} horizons fitted. You can browse other pages while training continues.</p>`;
      await new Promise((resolve) => setTimeout(resolve, 2500));
    }
  } catch (e) {
    target.innerHTML = note(e.message);
  } finally {
    if (id === runId) {
      pendingRequest = null;
      controls.forEach((el) => (el.disabled = false));
    }
  }
}

async function irrigation() {
  main.innerHTML = `<div class="wrap page">${heading("Water management", "Irrigation review", "Review the latest forecast alongside the recorded water inputs.")}
    <div class="grid"><section class="panel"><h2>Moisture outlook</h2><p id="outlook"></p><div id="review"></div></section>
    <section class="panel"><h2>Water inputs</h2><div id="water"></div><h3>Dry-soil warning</h3><div id="warning"></div>
    ${link("forecast", "Change forecast")}</section></div></div>`;
  const r = result || (await defaultForecast($("#outlook")));
  if (!r || !$("#review")) return;
  $("#outlook").innerHTML = (r.custom ? "Imported readings" : "Gallipoli archive") + "<br>" + summary(r);
  $("#review").innerHTML = pointTable(r);
  $("#warning").innerHTML = dryWarning(r);
  const flow = r.history.irrigation_flow_ls?.at(-1),
    rain = total(r.history.rain_15min);
  $("#water").innerHTML =
    `<div class="pair">Rainfall · 24 h<b>${rain == null ? "Unavailable" : rain.toFixed(1) + " mm"}</b></div>
    <div class="pair">Irrigation at window end<b>${flow == null ? "Unavailable" : flow.toFixed(2) + " L/s"}</b></div>`;
}

async function analytics(id) {
  metricData ??= await api("metrics");
  if (id !== routeId) return;
  main.innerHTML = `<div class="wrap page">${heading("Original experiments", "Model performance", "Compare recorded scores for the same sensor, input setting and chronological split.")}
    <div class="panel filters">${selectors(metrics)}${select("split", "Split", ["test", "val"], metrics.split)}${select("metric", "Metric", ["RMSE", "MAE", "R2"], metrics.metric)}</div>
    ${metricData.missing.length ? note("Missing results: " + metricData.missing.join(", ")) : ""}
    <section class="panel" id="comparison"></section></div>`;
  function display() {
    const { metric, setting, port, split } = metrics;
    const rows = metricData.rows.filter(
      (r) => r.setting === setting && r.port === port && r.split === split,
    );
    const values = rows.map((r) => r[metric]).filter(Number.isFinite);
    if (!values.length) {
      $("#comparison").innerHTML = note("No recorded scores for this selection.");
      return;
    }
    const min = Math.min(0, ...values),
      max = Math.max(0, ...values),
      range = max - min || 1;
    const title = {
      RMSE: "Root mean squared error",
      MAE: "Mean absolute error",
      R2: "Coefficient of determination",
    }[metric];
    const measure =
      metric === "R2"
        ? "Higher is better. R² can be negative."
        : "Lower is better. Errors are in soil water content fractions.";
    const point = (m, h) => rows.find((r) => r.model === m && r.horizon === h);
    $("#comparison").innerHTML = `<h2>${title}</h2><p>${measure}</p>
      <div class="scroll"><table class="scores"><thead><tr><th>Model</th>${data.horizons.map((h) => `<th>+${h}</th>`).join("")}</tr></thead>
      <tbody>${data.models
        .map(
          (m) =>
            `<tr><th>${label(m)}</th>${data.horizons
              .map((h) => {
                const row = point(m, h),
                  v = row?.[metric];
                if (v == null) return "<td>—</td>";
                const best = Math[metric === "R2" ? "max" : "min"](
                  ...rows.filter((r) => r.horizon === h && r[metric] != null).map((r) => r[metric]),
                );
                return `<td class="${v === best ? "best" : ""}" title="${row.n} samples">${v.toFixed(6)}<div class="track"><i style="left:${((Math.min(v, 0) - min) / range) * 100}%;width:${(Math.abs(v) / range) * 100}%;background:${v < 0 ? "var(--earth)" : "var(--green)"}"></i></div></td>`;
              })
              .join("")}</tr>`,
        )
        .join("")}</tbody></table></div>
      <p class="caption">Shaded cells mark the best recorded score per horizon. Bars share one scale.</p>
      <div class="caption">${data.horizons.map((h) => `${h} · ${[...new Set(rows.filter((r) => r.horizon === h).map((r) => r.n))].join(" / ") || "—"} samples`).join(" &nbsp; ")}</div>`;
  }
  bindFilters(metrics, ["setting", "depth", "port", "split", "metric"], display);
  display();
}

function toggleMenu(open) {
  $("#menu").setAttribute("aria-expanded", String(open));
  $("nav").classList.toggle("open", open);
}
async function route() {
  const id = ++routeId;
  runId++;
  clearChart();
  toggleMenu(false);
  const hash = location.hash.slice(1);
  active = ["dashboard", "forecast", "irrigation", "analytics"].includes(hash) ? hash : "overview";
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash === "#" + active) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  document.title = "PaniSense · " + active[0].toUpperCase() + active.slice(1);
  window.scrollTo(0, 0);
  main.innerHTML = '<p class="wrap busy" role="status">Loading field data…</p>';
  try {
    data = await api("overview");
    if (id !== routeId) return;
    if (!data.dates?.[state.setting]?.length && data.setting) state.setting = data.setting;
    if (active === "overview") {
      main.innerHTML = overview();
      if (hash === "how") $("#how").scrollIntoView({ behavior: "smooth" });
    } else if (active === "analytics") await analytics(id);
    else if (active === "forecast") forecast();
    else if (data.unavailable && !result)
      main.innerHTML = `<div class="wrap page">${note(data.unavailable)}${link("forecast", "Import readings")}</div>`;
    else if (active === "dashboard" && data.history) dashboard();
    else if (active === "irrigation") await irrigation();
    else main.innerHTML = note(data.unavailable);
  } catch (e) {
    if (id !== routeId) return;
    main.innerHTML = `<div class="wrap page">${note(e.message)}<button class="primary" id="retry">Try again</button></div>`;
    $("#retry").onclick = route;
  }
}

document.querySelectorAll("[data-icon]").forEach((el) => (el.innerHTML = icon(el.dataset.icon)));
$("#guide").onclick = () => {
  toggleMenu(false);
  $("dialog").showModal();
};
$("#menu").onclick = () => toggleMenu(!$("nav").classList.contains("open"));
$("nav").onclick = () => toggleMenu(false);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") toggleMenu(false);
});
window.addEventListener("hashchange", route);
route();
