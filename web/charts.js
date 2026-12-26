import { clock, date, pct } from "./ui.js";

const colors = ["#315C46", "#A87950", "#86A995"];
let observer;

export function clearChart() {
  observer?.disconnect();
}

export function chart(host, labels, series, times, spaced = false) {
  clearChart();
  const values = series.flatMap((s) => s.values).filter(Number.isFinite);
  if (!values.length) {
    host.textContent = "No observations for this window.";
    return;
  }
  const min = Math.min(...values),
    max = Math.max(...values);
  const pad = Math.max(0.001, (max - min) * 0.15);
  const bottom = min - pad,
    top = max + pad;
  const size = labels.length;
  const x = (i, w) => 54 + ((w - 80) * i) / (size - 1);
  const y = (v) => 18 + ((top - v) / (top - bottom)) * 188;
  host.innerHTML = `<div class="legend">${series.map((s, i) => `<span style="--ink:${colors[i]}">${s.name}</span>`).join("")}</div>
    <div class="plot"><svg height="248" width="100%" role="img" aria-label="Soil moisture as a percentage"></svg>
    <input aria-label="Inspect a reading" type="range" min="0" max="${size - 1}" value="${size - 1}" step="1"></div>
    <div class="reading" aria-live="polite"></div>`;
  const svg = host.querySelector("svg"),
    slider = host.querySelector("input");
  function inspect() {
    const i = +slider.value,
      w = svg.clientWidth;
    svg.querySelector(".cursor")?.setAttribute("transform", `translate(${x(i, w)},0)`);
    const readout = `${date(times[i])} · ${clock(times[i])} &nbsp; ${series.map((s) => `${s.name} <b>${pct(s.values[i], 3)}</b>`).join(" &nbsp; ")}`;
    host.querySelector(".reading").innerHTML = readout;
    slider.setAttribute("aria-valuetext", host.querySelector(".reading").textContent);
    svg.querySelectorAll(".cursor circle").forEach((dot, n) => {
      const v = series[n].values[i];
      dot.setAttribute("cy", v == null ? -10 : y(v));
    });
  }
  slider.oninput = inspect;
  slider.onpointermove = (e) => {
    if (e.pointerType !== "mouse") return;
    const rect = slider.getBoundingClientRect();
    slider.value = Math.round(((e.clientX - rect.left) / rect.width) * (size - 1));
    inspect();
  };
  function draw() {
    const w = svg.clientWidth;
    const ticks = spaced ? [0, 1, 2, 3, 4] : [0, 24, 48, 72, size - 1];
    const grid = Array.from({ length: 5 }, (_, i) => {
      const v = bottom + ((top - bottom) * i) / 4;
      return `<path d="M54 ${y(v)} H${w - 26}" stroke="#dce9df" stroke-dasharray="4 4"/><text x="46" y="${y(v) + 4}" text-anchor="end">${pct(v, 2)}</text>`;
    }).join("");
    const marks = ticks
      .map((i) => `<text x="${x(i, w)}" y="232" text-anchor="middle">${labels[i]}</text>`)
      .join("");
    const curves = series
      .map(({ values }, n) => {
        let path = "",
          dots = "";
        values.forEach((v, i) => {
          if (v == null) return;
          path += `${values[i - 1] == null ? "M" : "L"}${x(i, w)},${y(v)} `;
          if (spaced)
            dots += `<circle cx="${x(i, w)}" cy="${y(v)}" r="4" fill="${colors[n]}" stroke="white" stroke-width="1.5"/>`;
        });
        return `<path d="${path}" fill="none" stroke="${colors[n]}" stroke-width="2.5" stroke-linejoin="round" ${spaced && n === 0 ? 'stroke-dasharray="6 4"' : ""}/>${dots}`;
      })
      .join("");
    svg.innerHTML =
      grid +
      marks +
      curves +
      `<g class="cursor"><path d="M0 12V210" stroke="#86A995"/>${series.map((_, i) => `<circle r="5" fill="${colors[i]}" stroke="white" stroke-width="2"/>`).join("")}</g>`;
    inspect();
  }
  observer = new ResizeObserver(draw);
  observer.observe(svg);
  draw();
}
